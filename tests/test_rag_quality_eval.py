import json

import pytest

from documenta_works.chat_controller import ChatController
from documenta_works.document_content import SHEET_MIME, SLIDE_MIME
from documenta_works.paths import resolve_paths
from documenta_works.request_audit import RequestJournal
from documenta_works.search import AuthorizedSearch
from documenta_works.semantic_context import SemanticContext
from documenta_works.sync import sync_inventory
from test_agent_sync_access import FakeDrive, context
from test_chat_controller import finished
from test_semantic_context import MemoryStore
from tools.evaluate_rag_quality import (
    evaluate_turn_groundedness,
    evaluate_with_judge,
    extract_citations,
    parse_judge_verdict,
)


class DomainEmbeddings:
    """Deterministic multi-dimensional embeddings separating security, accounts, and infra topics."""

    fingerprint = 'eval-domain-v1'
    dimension = 4

    def chunks(self, text):
        return [
            {'offset': start, 'length': len(text[start:start + 600]), 'text': text[start:start + 600]}
            for start in range(0, len(text), 600)
        ]

    def embed(self, texts):
        vectors = []
        for text in texts:
            low = text.lower()
            s_sec = 1.0 if any(k in low for k in ('segurança', 'seguranca', 'mfa', 'iam', 'waf', 'assessment')) else 0.1
            s_time = 1.0 if any(k in low for k in ('prazo', 'prazos', 'dias úteis', 'dias uteis', 'responsável', 'responsavel')) else 0.1
            s_acc = 1.0 if any(k in low for k in ('estrutura', 'contas', 'bankeiro', 'shared services', 'autocred')) else 0.1
            s_ops = 1.0 if any(k in low for k in ('gmud', 'api gateway', 'cache', 'dns', 'mibo')) else 0.1
            vectors.append([s_sec, s_time, s_acc, s_ops])
        return vectors


class GroundedSynthesizerProvider:
    """Simulates a faithful assistant that synthesizes only from provided payload['documents']."""

    def __init__(self):
        self.prompts = []
        self.payloads = []

    def readiness(self):
        return {'id': 'kiro', 'label': 'Kiro', 'available': True, 'version': '2.20.1', 'message': 'Ready'}

    async def reply(self, prompt, on_chunk, cancel_event):
        self.prompts.append(prompt)
        payload = json.loads(prompt.splitlines()[-1])
        self.payloads.append(payload)
        docs = payload.get('documents', [])
        q_norm = payload.get('question', '').lower()

        lines = []
        for doc in docs:
            num = doc['number']
            txt = doc['text']
            if 'bankeiro' in q_norm or 'estrutura' in q_norm:
                if 'Shared Services' in txt or 'bankeiro.com.br' in txt:
                    lines.append(f"Documento [{num}] ({doc['name']}): {txt.strip()} [{num}].")
            elif 'responsável' in q_norm or 'responsavel' in q_norm:
                if 'Felipe Oliveira' in txt or 'Henrique' in txt or 'Prazo:' in txt:
                    lines.append(f"Segundo [{num}], {txt.strip()} [{num}].")
            elif 'prazo' in q_norm or 'segurança' in q_norm or 'seguranca' in q_norm:
                lines.append(f"Evidência [{num}]: {txt.strip()} [{num}].")

        if 'prazo' in q_norm and not any('dias úteis' in d['text'] for d in docs):
            lines.append(
                'Entretanto, os prazos específicos por categoria de alteração não foram encontrados nos documentos lidos.'
            )

        answer = '\n'.join(lines) if lines else 'Não foram encontrados trechos suficientes para responder.'
        on_chunk(answer)
        return answer


class RubricJudgeProvider:
    """Evaluates assistant answers against the Judge JSON rubric contract."""

    async def reply(self, prompt, on_chunk, cancel_event):
        payload = json.loads(prompt.splitlines()[-1])
        answer = payload['assistantAnswer']
        docs = payload['documents']
        expected_facts = payload.get('expectedFacts', [])

        doc_nums = {int(d['number']): d for d in docs if isinstance(d.get('number'), int)}
        cited = extract_citations(answer)
        invalid_citations = [n for n in cited if n not in doc_nums]

        all_doc_text = ' '.join(d.get('text', '') for d in docs).lower()
        missing = [f for f in expected_facts if f.lower() not in answer.lower()]
        unsupported = [f for f in expected_facts if f.lower() in answer.lower() and f.lower() not in all_doc_text]

        faithfulness = 1.0 if not invalid_citations and not unsupported else 0.0
        completeness = (len(expected_facts) - len(missing)) / len(expected_facts) if expected_facts else 1.0
        continuity = 1.0 if (not payload.get('previousQuestions') or completeness == 1.0) else 0.5
        verdict = 'pass' if faithfulness == 1.0 and completeness == 1.0 else 'fail'

        response = json.dumps({
            'faithfulness': faithfulness,
            'completeness': completeness,
            'continuity': continuity,
            'unsupportedClaims': unsupported,
            'missingExpectedFacts': missing,
            'invalidCitations': invalid_citations,
            'verdict': verdict,
        }, ensure_ascii=False)
        on_chunk(response)
        return response


def test_rag_eval_benchmark_dpaschoal_and_intelbras_multi_turn(tmp_path):
    api = FakeDrive()
    api.items['container'] = {
        'id': 'container', 'name': 'Clientes - Documentação Técnica',
        'mimeType': 'application/vnd.google-apps.folder', 'parents': ['root'],
    }
    api.items['dp_main'] = {
        'id': 'dp_main', 'name': 'DPaschoal',
        'mimeType': 'application/vnd.google-apps.folder', 'parents': ['container'],
    }
    api.items['dp_autocred'] = {
        'id': 'dp_autocred', 'name': 'Dpaschoal (Autocred)',
        'mimeType': 'application/vnd.google-apps.folder', 'parents': ['container'],
    }
    api.items['intelbras'] = {
        'id': 'intelbras', 'name': 'Intelbras',
        'mimeType': 'application/vnd.google-apps.folder', 'parents': ['container'],
    }
    api.items['nexai'] = {
        'id': 'nexai', 'name': 'NEX AI',
        'mimeType': 'application/vnd.google-apps.folder', 'parents': ['container'],
    }
    api.items['dms'] = {
        'id': 'dms', 'name': 'DMS',
        'mimeType': 'application/vnd.google-apps.folder', 'parents': ['container'],
    }

    # DPaschoal documents (including an unindexed 2025 Bankeiro doc and a 2026 GMUD)
    api.items['dp_bankeiro'] = {
        'id': 'dp_bankeiro',
        'name': '(PE) - Estrutura de Contas (Bankeiro) - Dpaschoal - Abril.2025 #54522',
        'mimeType': 'application/vnd.google-apps.document',
        'parents': ['dp_main'],
        'version': '120',
        'modifiedTime': '2025-05-13T11:33:14Z',
        'webViewLink': 'https://docs.google.com/document/d/dp_bankeiro/edit',
    }
    api.items['dp_briefing'] = {
        'id': 'dp_briefing',
        'name': 'Briefing - Dpaschoal (Autocred)',
        'mimeType': 'application/vnd.google-apps.document',
        'parents': ['dp_autocred'],
        'version': '78',
        'modifiedTime': '2025-07-08T18:09:25Z',
        'webViewLink': 'https://docs.google.com/document/d/dp_briefing/edit',
    }
    api.items['dp_gmud'] = {
        'id': 'dp_gmud',
        'name': '[Dpaschoal] GMUD - Ativação cache no API Gateway - 02.06.26',
        'mimeType': 'application/vnd.google-apps.document',
        'parents': ['dp_main'],
        'version': '45',
        'modifiedTime': '2026-06-02T22:24:33Z',
        'webViewLink': 'https://docs.google.com/document/d/dp_gmud/edit',
    }
    api.items['nex_contas'] = {
        'id': 'nex_contas',
        'name': '[NEX AI & Dati] - Encerramento - Estrutura de Contas - 15/05/2026',
        'mimeType': SLIDE_MIME,
        'parents': ['nexai'],
        'version': '69',
        'modifiedTime': '2026-10-30T11:56:44Z',
        'webViewLink': 'https://docs.google.com/presentation/d/nex_contas/edit',
    }

    # Intelbras documents
    api.items['ib_assessment'] = {
        'id': 'ib_assessment',
        'name': 'Resultado Assessment de Segurança - Intelbras [Nov/2025]',
        'mimeType': SLIDE_MIME,
        'parents': ['intelbras'],
        'version': '277',
        'modifiedTime': '2026-02-24T13:29:57Z',
        'webViewLink': 'https://docs.google.com/presentation/d/ib_assessment/edit',
    }
    api.items['ib_seguranca'] = {
        'id': 'ib_seguranca',
        'name': 'Intelbras Segurança',
        'mimeType': 'application/vnd.google-apps.document',
        'parents': ['intelbras'],
        'version': '148',
        'modifiedTime': '2026-03-04T11:12:39Z',
        'webViewLink': 'https://docs.google.com/document/d/ib_seguranca/edit',
    }
    api.items['ib_escopo'] = {
        'id': 'ib_escopo',
        'name': 'Estimativa | Escopo Técnico - Intelbras - Ações Segurança',
        'mimeType': SHEET_MIME,
        'parents': ['intelbras'],
        'version': '219',
        'modifiedTime': '2026-03-13T12:35:29Z',
        'webViewLink': 'https://docs.google.com/spreadsheets/d/ib_escopo/edit',
    }
    api.items['dms_doc'] = {
        'id': 'dms_doc',
        'name': 'Assessment Cliente DMS',
        'mimeType': 'application/vnd.google-apps.document',
        'parents': ['dms'],
        'version': '1',
        'modifiedTime': '2026-09-25T16:15:07Z',
        'webViewLink': 'https://docs.google.com/document/d/dms_doc/edit',
    }

    texts = {
        'f1': 'Documento base.',
        'dp_bankeiro': 'A nova estrutura de contas Bankeiro da DPaschoal separa as contas Shared Services, Workloads PRD e Workloads HML.',
        'dp_briefing': 'Parceiro Mblabs responde pelo ambiente bankeiro.com.br (Leonardo Nori).',
        'dp_gmud': 'Ativação de cache no stage PRD do API Gateway.',
        'ib_seguranca': 'Ações sem custo e sem impacto: Prazo: 30 dias úteis. Ações sem custo com impacto: Prazo: 90 dias úteis.',
        'dms_doc': 'Ambiente exclusivo da empresa DMS.',
    }
    slides_texts = {
        'nex_contas': 'Estrutura de contas da NEX AI com Control Tower.',
        'ib_assessment': 'Achados de segurança: 9 contas root sem MFA ativo e 48 buckets S3 públicos.',
    }
    sheets_texts = {
        'ib_escopo': 'Nome do Cliente/Projeto: Intelbras - Ações Segurança | Arquiteto responsável: Felipe Oliveira | Migração com DMS avaliada.',
    }

    def read_doc(fid):
        return {'documentId': fid, 'body': {'content': [
            {'paragraph': {'elements': [{'textRun': {'content': texts[fid]}}]}}
        ]}}

    # Simulate dp_bankeiro being unindexed during initial prepare to verify unindexed title-matched recovery.
    def prepare_read_doc(fid):
        if fid == 'dp_bankeiro':
            raise RuntimeError('transient')
        return read_doc(fid)

    api.read_document = prepare_read_doc
    api.read_presentation = lambda fid: {
        'presentationId': fid,
        'slides': [{'pageElements': [{'shape': {'text': {'textElements': [
            {'textRun': {'content': slides_texts[fid]}}
        ]}}}]}],
    }
    api.read_spreadsheet = lambda fid: {
        'spreadsheetId': fid,
        'sheets': [{'properties': {'title': 'Escopo'}, 'data': [{'rowData': [
            {'values': [{'formattedValue': sheets_texts[fid]}]}
        ]}]}],
    }

    ctx = {**context(), 'root_id': 'container', 'root_ids': ['container']}
    data_dir = tmp_path / 'context_data'
    sync_inventory(api, ctx, data_dir)

    # Explicitly confirm both DPaschoal folders in folder_associations.json.
    (data_dir / 'folder_associations.json').write_text(json.dumps({
        'dp_main': {'name': 'DPaschoal', 'confirmed': True},
        'dp_autocred': {'name': 'DPaschoal', 'confirmed': True},
    }))

    service = AuthorizedSearch(api, ctx, data_dir)
    store = MemoryStore()
    store.state['model'] = DomainEmbeddings.fingerprint
    store.state['dimension'] = DomainEmbeddings.dimension
    semantic = SemanticContext(service, store, lambda: DomainEmbeddings())
    service.semantic = semantic
    assert semantic.prepare(100)['status'] == 'partial'
    api.read_document = read_doc

    paths = resolve_paths(tmp_path / 'app_home', 'linux')
    provider = GroundedSynthesizerProvider()
    judge = RubricJudgeProvider()
    chat = ChatController(
        paths=paths,
        service_factory=lambda: service,
        provider_factory=lambda: provider,
        journal_factory=lambda: RequestJournal(paths.logs / 'requests'),
    )

    # --- CASE 1: DPaschoal Bankeiro structure (with confirmed multi-folder association & unindexed target doc) ---
    chat.send('Como ficou a nova estrutura de Contas bankeiro da Dpaschoal?')
    state1 = finished(chat)
    ans1 = state1['messages'][-1]
    payload1 = provider.payloads[-1]

    eval1 = evaluate_turn_groundedness(
        answer_text=ans1['text'],
        sources=ans1['sources'],
        documents=payload1['documents'],
        expected_doc_ids={'(PE) - Estrutura de Contas (Bankeiro) - Dpaschoal', 'Briefing - Dpaschoal (Autocred)'},
        expected_client='DPaschoal',
        required_facts=(
            ('Shared Services', 'Estrutura de Contas (Bankeiro)'),
            ('bankeiro.com.br', 'Briefing - Dpaschoal (Autocred)'),
        ),
        forbidden_terms=('NEX AI',),
    )
    assert eval1['passed'], f"Case 1 failed groundedness: {eval1}"
    verdict1 = evaluate_with_judge(
        judge,
        question=payload1['question'],
        previous_questions=payload1['previousQuestions'],
        documents=payload1['documents'],
        answer_text=ans1['text'],
        expected_facts=['Shared Services', 'bankeiro.com.br'],
    )
    assert verdict1['verdict'] == 'pass'
    assert verdict1['faithfulness'] == 1.0 and verdict1['completeness'] == 1.0

    # --- CASE 2: Switch to Intelbras and run 3-turn sequence (with technical collision DMS) ---
    chat.send('Quais foram as alterações de segurança oferecidas para Intelbras e seus prazos?')
    state2 = finished(chat)
    ans2 = state2['messages'][-1]
    payload2 = provider.payloads[-1]

    eval2 = evaluate_turn_groundedness(
        answer_text=ans2['text'],
        sources=ans2['sources'],
        documents=payload2['documents'],
        expected_doc_ids={'Resultado Assessment de Segurança - Intelbras', 'Intelbras Segurança'},
        expected_client='Intelbras',
        required_facts=(
            ('9 contas root sem MFA', 'Resultado Assessment de Segurança'),
            ('30 dias úteis', 'Intelbras Segurança'),
            ('90 dias úteis', 'Intelbras Segurança'),
        ),
        forbidden_terms=('DPaschoal', 'NEX AI', 'empresa DMS'),
    )
    assert eval2['passed'], f"Case 2 Turn 1 failed groundedness: {eval2}"

    # Turn 2: Mentioning technical term "DMS" must not switch client to DMS or fail with ambiguity.
    chat.send('E teve migração com DMS prevista nesse escopo de segurança?')
    state3 = finished(chat)
    ans3 = state3['messages'][-1]
    payload3 = provider.payloads[-1]
    assert payload3.get('client') == 'Intelbras'
    eval3 = evaluate_turn_groundedness(
        answer_text=ans3['text'],
        sources=ans3['sources'],
        documents=payload3['documents'],
        expected_doc_ids={'Estimativa | Escopo Técnico - Intelbras - Ações Segurança'},
        expected_client='Intelbras',
        required_facts=(('Migração com DMS', 'Estimativa | Escopo Técnico'),),
        forbidden_terms=('empresa DMS',),
    )
    assert eval3['passed'], f"Case 2 Turn 2 failed groundedness: {eval3}"

    # Turn 3: Long follow-up (> 160 chars) without repeating "Intelbras" or "segurança".
    long_q = (
        'Para cada uma dessas mudanças citadas anteriormente, informe também quem é o arquiteto '
        'responsável documentado no escopo e confirme os prazos de 30 e 90 dias úteis.'
    )
    assert len(long_q) > 160
    chat.send(long_q)
    state4 = finished(chat)
    ans4 = state4['messages'][-1]
    payload4 = provider.payloads[-1]
    assert payload4.get('client') == 'Intelbras'

    eval4 = evaluate_turn_groundedness(
        answer_text=ans4['text'],
        sources=ans4['sources'],
        documents=payload4['documents'],
        expected_doc_ids={'Estimativa | Escopo Técnico - Intelbras - Ações Segurança', 'Intelbras Segurança'},
        expected_client='Intelbras',
        required_facts=(
            ('Felipe Oliveira', 'Estimativa | Escopo Técnico'),
            ('30 dias úteis', 'Intelbras Segurança'),
        ),
        forbidden_terms=('DPaschoal', 'empresa DMS'),
    )
    assert eval4['passed'], f"Case 2 Turn 3 failed groundedness: {eval4}"
    verdict4 = evaluate_with_judge(
        judge,
        question=payload4['question'],
        previous_questions=payload4['previousQuestions'],
        documents=payload4['documents'],
        answer_text=ans4['text'],
        expected_facts=['Felipe Oliveira', '30 dias úteis'],
    )
    assert verdict4['verdict'] == 'pass'


def test_judge_detects_hallucinated_claims_and_invalid_citations():
    docs = [{'number': 1, 'name': 'Intelbras Segurança', 'path': ['Intelbras'], 'text': 'Prazo: 30 dias úteis.'}]
    sources = [{'number': 1, 'name': 'Intelbras Segurança', 'path': ['Intelbras'], 'url': 'https://docs.google.com/document/d/1/edit'}]

    bad_eval = evaluate_turn_groundedness(
        answer_text='O prazo é de 30 dias úteis [99] para o cliente NEX AI.',
        sources=sources,
        documents=docs,
        expected_doc_ids={'Intelbras Segurança'},
        expected_client='Intelbras',
        required_facts=(('30 dias úteis', 'Intelbras Segurança'),),
        forbidden_terms=('NEX AI',),
    )
    assert not bad_eval['passed']
    assert bad_eval['invalidCitations'] == [99]
    assert bad_eval['ungroundedFacts'] == ['30 dias úteis']
    assert bad_eval['forbiddenHits'] == ['NEX AI']

    with pytest.raises(ValueError):
        parse_judge_verdict('{"faithfulness": 1.5, "completeness": 1.0, "continuity": 1.0, "unsupportedClaims": [], "missingExpectedFacts": [], "invalidCitations": [], "verdict": "pass"}')
