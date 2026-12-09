import asyncio
import json
import threading
import time
from types import SimpleNamespace

import pytest

from documenta_works.paths import resolve_paths
from documenta_works.request_audit import RequestJournal


def result(status='ok'):
    return {'status': status, 'coverage': {'complete': status == 'ok'}, 'results': [{
        'status': 'ok', 'contentRead': True, 'liveDriveAccessChecked': True, 'text': 'PRIVATE_PASSAGE: restauração de backup.',
        'source': {'fileId': 'f1', 'name': 'Procedimento de backup', 'path': ['Cliente'],
                   'webViewLink': 'https://docs.google.com/document/d/f1/edit', 'version': '1'},
        'readAt': '2026-11-13T12:00:00+00:00'}]}


class Provider:
    def __init__(self):
        self.prompts = []
        self.wait = None

    def readiness(self):
        return {'id': 'kiro', 'label': 'Kiro', 'available': True, 'version': '2.20.1', 'message': 'Kiro instalado'}

    async def reply(self, prompt, on_chunk, cancel_event):
        self.prompts.append(prompt)
        if self.wait:
            while not cancel_event.is_set() and not self.wait.is_set():
                await asyncio.sleep(.01)
        if cancel_event.is_set():
            return ''
        on_chunk('ANSWER_SENTINEL: ')
        on_chunk('use o procedimento [1].')
        return 'ANSWER_SENTINEL: use o procedimento [1].'


def rig(tmp_path, search_result=None, journal_factory=None):
    from documenta_works.chat_controller import ChatController
    paths = resolve_paths(tmp_path, 'linux')
    calls = []
    def search(query):
        calls.append(query)
        return result() if search_result is None else search_result
    service = SimpleNamespace(context={'account_id': 'a', 'root_id': 'r'}, search_context=search)
    provider = Provider()
    controller = ChatController(paths=paths, service_factory=lambda: service,
                                provider_factory=lambda: provider,
                                journal_factory=journal_factory or (lambda: RequestJournal(paths.logs / 'requests')))
    return controller, calls, provider


def finished(controller):
    deadline = time.monotonic() + 5
    while controller.status()['busy'] and time.monotonic() < deadline:
        time.sleep(.01)
    assert not controller.status()['busy']
    return controller.status()


@pytest.mark.parametrize("assistant,label", [("codex", "Codex"), ("claude-code", "Claude Code")])
def test_default_chat_uses_configured_assistant(tmp_path, monkeypatch, assistant, label):
    from documenta_works import assistants
    from documenta_works.chat_controller import ChatController

    paths = resolve_paths(tmp_path, 'linux')
    paths.config.mkdir(parents=True, exist_ok=True)
    (paths.config / 'config.json').write_text(json.dumps(dict(
        schemaVersion=1, account_id='a', root_id='r', credential_ref='ref', assistant=assistant,
    )), encoding='utf-8')
    monkeypatch.setattr(assistants, 'resolve_binary', lambda binary: None)
    provider = ChatController(paths=paths).status()['provider']
    assert provider['id'] == assistant and provider['label'] == label
    assert not provider['available']
    assert label in provider['message']


@pytest.mark.parametrize("assistant,event", [
    ("codex", {"type": "item.completed", "item": {"type": "agent_message", "text": "Resposta [1]"}}),
    ("claude-code", {"result": "Resposta [1]", "is_error": False}),
])
def test_assistant_cli_reads_prompt_from_stdin(tmp_path, monkeypatch, assistant, event):
    import sys
    from documenta_works import chat_providers

    cli = chat_providers.AssistantCLI(assistant)
    monkeypatch.setattr(cli, "_binary", lambda: "/assistant")
    spawn = asyncio.create_subprocess_exec
    code = (
        "import json,sys; assert sys.stdin.read() == 'pergunta e fontes'; "
        f"print({json.dumps(json.dumps(event))})"
    )

    async def start(binary, *args, **kwargs):
        assert binary == "/assistant"
        assert "pergunta e fontes" not in args
        assert kwargs["cwd"] != str(tmp_path)
        return await spawn(sys.executable, "-c", code, **kwargs)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", start)
    chunks = []
    assert asyncio.run(cli.reply("pergunta e fontes", chunks.append, threading.Event())) == "Resposta [1]"
    assert chunks == ["Resposta [1]"]


def test_client_scope_survives_long_followups_expansion_and_pagination(tmp_path):
    chat, _, provider = rig(tmp_path)
    service = chat.service_factory()
    calls, metadata_calls = [], []
    service.chat_clients = lambda q: [c for c in ('Intelbras', 'Netcred') if c.lower() in q.lower()]
    def search(query, client='', limit=10, offset=0, priority_ids=()):
        calls.append((client, offset, query, tuple(priority_ids)))
        data = result()
        data['results'][0]['source']['path'] = [client]
        data['pagination'] = {'offset': offset, 'limit': 10, 'nextOffset': 10 if offset == 0 else None, 'totalCandidates': 20}
        return data
    def metadata(query, exclude_ids=(), limit=5, client=''):
        metadata_calls.append(client)
        return []
    service.search_context, service.related_metadata = search, metadata
    questions = [
        'Quais foram os prazos das alterações do cliente Intelbras?',
        'Quem ficou responsável por essas alterações?',
        'Para cada alteração de segurança citada, informe o responsável explicitamente documentado. '
        'Quando não houver associação entre pessoa e alteração, escreva responsável não identificado. '
        'Não use responsáveis de outros projetos.',
    ]
    for question in questions:
        chat.send(question)
        finished(chat)
    assert [c[0] for c in calls] == ['Intelbras'] * 3
    answer = chat.status()['messages'][-1]
    chat.load_more(answer['id'])
    finished(chat)
    assert calls[-1][:2] == ('Intelbras', 10)
    assert metadata_calls == ['Intelbras'] * 4
    chat.send('Agora quais são os prazos da Netcred?')
    finished(chat)
    assert calls[-1][0] == 'Netcred'
    assert 'Intelbras' not in calls[-1][2]
    assert calls[-1][3] == ()
    chat.clear()
    chat.send('Quais são os prazos?')
    finished(chat)
    assert calls[-1][0] == ''


def test_ambiguous_client_does_not_search_or_call_model(tmp_path):
    chat, calls, provider = rig(tmp_path)
    chat.service_factory().chat_clients = lambda q: ['Intelbras', 'Netcred']
    chat.send('Quais alterações de Intelbras e Netcred?')
    state = finished(chat)
    assert not calls and not provider.prompts
    assert state['error']['code'] == 'client_ambiguous'


def test_auto_expansion_keeps_client_and_account_change_clears_it(tmp_path):
    chat, _, provider = rig(tmp_path)
    service = chat.service_factory()
    service.chat_clients = lambda q: ['Intelbras'] if 'Intelbras' in q else []
    calls = []
    def search(query, client='', limit=10, offset=0, priority_ids=()):
        calls.append((client, offset))
        data = result()
        data['pagination'] = {'offset': offset, 'limit': 10, 'nextOffset': 10 if offset == 0 else None, 'totalCandidates': 20}
        return data
    async def reply(prompt, on_chunk, cancel):
        provider.prompts.append(prompt)
        text = 'Não encontrei o responsável nos trechos.'
        on_chunk(text)
        return text
    provider.reply = reply
    service.search_context = search
    chat.send('Quais são os responsáveis da Intelbras?')
    finished(chat)
    assert calls == [('Intelbras', 0), ('Intelbras', 10)]
    service.context['account_id'] = 'other-account'
    chat.send('Quem ficou responsável?')
    finished(chat)
    assert calls[-1][0] == ''


def test_view_does_not_retrieve_or_start_ai(tmp_path):
    chat, calls, provider = rig(tmp_path)
    assert chat.status()['messages'] == []
    assert chat.status()['provider']['available']
    assert calls == provider.prompts == []


def test_answer_streams_with_sources_without_transcript_in_journal(tmp_path):
    chat, calls, provider = rig(tmp_path)
    chat.send('QUESTION_SENTINEL: como recuperar dados?')
    state = finished(chat)
    answer = state['messages'][-1]
    assert answer['status'] == 'complete'
    assert answer['text'] == 'ANSWER_SENTINEL: use o procedimento [1].'
    assert answer['sources'][0]['url'].startswith('https://docs.google.com/')
    assert 'PRIVATE_PASSAGE' in provider.prompts[0]
    raw = b''.join(p.read_bytes() for p in tmp_path.rglob('*.json'))
    assert b'chat_turn' in raw
    assert all(secret not in raw for secret in [b'QUESTION_SENTINEL', b'ANSWER_SENTINEL', b'PRIVATE_PASSAGE', b'Procedimento de backup'])


@pytest.mark.parametrize('blocked', ['semantic_index_not_ready', 'access_unverified', 'semantic_index_unavailable', 'content_authorization_required'])
def test_blocked_search_never_calls_paid_ai(tmp_path, blocked):
    chat, calls, provider = rig(tmp_path, {'status': blocked, 'results': []})
    chat.send('Qual é o procedimento?')
    state = finished(chat)
    assert state['messages'][-1]['status'] == 'error'
    assert not provider.prompts


def test_no_results_does_not_invent_document_or_call_ai(tmp_path):
    chat, calls, provider = rig(tmp_path, {'status': 'ok', 'results': []})
    chat.send('Existe documentação sobre o assunto?')
    state = finished(chat)
    assert not provider.prompts and state['messages'][-1]['sources'] == []
    assert 'encontrei' in state['messages'][-1]['text'].lower()


def test_partial_coverage_is_preserved(tmp_path):
    chat, calls, provider = rig(tmp_path, result('partial'))
    chat.send('Como recuperar dados?')
    state = finished(chat)
    assert not state['messages'][-1]['coverage']['complete']


def test_cancel_and_busy_prevent_duplicate_prompts(tmp_path):
    chat, calls, provider = rig(tmp_path)
    provider.wait = threading.Event()
    chat.send('Como recuperar dados?')
    with pytest.raises(Exception):
        chat.send('Não duplicar')
    chat.cancel()
    state = finished(chat)
    assert state['messages'][-1]['status'] == 'cancelled'
    chat.clear()
    assert chat.status()['messages'] == []


def test_audit_failure_blocks_before_search(tmp_path):
    def unavailable():
        raise RuntimeError('SECRET_DETAIL')
    chat, calls, provider = rig(tmp_path, journal_factory=unavailable)
    chat.send('Como recuperar dados?')
    state = finished(chat)
    assert calls == provider.prompts == []
    assert 'SECRET_DETAIL' not in json.dumps(state)


def test_untrusted_source_url_is_not_sent_or_rendered(tmp_path):
    data = result()
    data['results'][0]['source']['webViewLink'] = 'javascript:alert(1)'
    chat, calls, provider = rig(tmp_path, data)
    chat.send('Como recuperar dados?')
    state = finished(chat)
    assert not provider.prompts and not state['messages'][-1]['sources']


def test_previous_passages_and_answers_are_not_reused_as_evidence(tmp_path):
    chat, calls, provider = rig(tmp_path)
    chat.send('Primeira pergunta')
    finished(chat)
    chat.send('E os prazos?')
    finished(chat)
    assert 'Primeira pergunta' in provider.prompts[-1]
    assert 'ANSWER_SENTINEL' not in provider.prompts[-1]


def test_account_change_discards_previous_conversation_context(tmp_path):
    chat, calls, provider = rig(tmp_path)
    chat.send('OLD_ACCOUNT_QUESTION')
    finished(chat)
    original_factory = chat.service_factory
    service = original_factory()
    service.context['account_id'] = 'new-account'
    chat.send('NEW_ACCOUNT_QUESTION')
    state = finished(chat)
    chat.send('FOLLOW_UP_QUESTION')
    finished(chat)
    assert 'OLD_ACCOUNT_QUESTION' not in provider.prompts[-1]
    assert all(m['text'] != 'OLD_ACCOUNT_QUESTION' for m in state['messages'])


@pytest.mark.parametrize('message', ['', ' ' * 4, None, 'x' * 901])
def test_invalid_message_does_not_start_work(tmp_path, message):
    chat, calls, provider = rig(tmp_path)
    with pytest.raises(Exception):
        chat.send(message)
    assert not chat.status()['messages']


def test_config_change_hides_history_before_next_send(tmp_path):
    chat, calls, provider = rig(tmp_path)
    chat.send('PRIVATE_OLD_ACCOUNT')
    finished(chat)
    chat.paths.config.mkdir(parents=True, exist_ok=True)
    (chat.paths.config / 'config.json').write_text('{"account_id":"other"}')
    assert chat.status()['messages'] == []


def test_cancel_stalled_retrieval_releases_chat_and_ignores_late_result(tmp_path):
    chat, calls, provider = rig(tmp_path)
    started, release = threading.Event(), threading.Event()
    def blocked(query):
        started.set()
        release.wait(10)
        return result()
    chat.service_factory().search_context = blocked
    try:
        chat.send('Primeira pergunta')
        assert started.wait(2)
        chat.cancel()
        assert finished(chat)['messages'][-1]['status'] == 'cancelled'
        chat.clear()
        chat.send('Outra pergunta')
        assert finished(chat)['messages'][-1]['status'] == 'error'
        assert not provider.prompts
    finally:
        release.set()
    chat.close()
    assert not provider.prompts


def test_stalled_retrieval_has_total_turn_timeout(tmp_path, monkeypatch):
    import documenta_works.chat_controller as module
    monkeypatch.setattr(module, 'TURN_TIMEOUT', .15)
    chat, calls, provider = rig(tmp_path)
    release = threading.Event()
    def blocked(query):
        release.wait(10)
        return result()
    chat.service_factory().search_context = blocked
    try:
        chat.send('Pergunta')
        assert finished(chat)['error']['code'] == 'kiro_timeout'
        assert not provider.prompts
    finally:
        release.set()


def test_config_change_during_response_cancels_and_clears(tmp_path):
    chat, calls, provider = rig(tmp_path)
    provider.wait = threading.Event()
    chat.send('PRIVATE_OLD_ACCOUNT')
    deadline = time.monotonic() + 2
    while not provider.prompts and time.monotonic() < deadline:
        time.sleep(.01)
    assert provider.prompts
    chat.paths.config.mkdir(parents=True, exist_ok=True)
    (chat.paths.config / 'config.json').write_text('{"account_id":"other"}')
    assert chat.status()['messages'] == []
    assert finished(chat)['messages'] == []


def test_budget_exceeded_reports_timeout_message_instead_of_not_found(tmp_path):
    chat, calls, provider = rig(tmp_path, {
        'status': 'partial', 'results': [], 'budgetExceeded': True,
        'coverage': {'complete': False},
        'message': 'Orçamento de busca atingido. Nenhum trecho sem validação final foi retornado.',
    })
    chat.send('Procure as documentações recentes do grupo saga')
    state = finished(chat)
    answer = state['messages'][-1]
    assert not provider.prompts
    assert 'Orçamento de busca atingido' in answer['text']
    assert 'Não encontrei trechos' not in answer['text']


def test_modified_time_is_forwarded_to_sources_and_prompt(tmp_path):
    data = result()
    data['results'][0]['source']['modifiedTime'] = '2026-11-10T19:09:54Z'
    chat, calls, provider = rig(tmp_path, data)
    chat.send('Quais os documentos recentes?')
    state = finished(chat)
    answer = state['messages'][-1]
    assert answer['sources'][0]['modifiedTime'] == '2026-11-10T19:09:54Z'
    assert '2026-11-10T19:09:54Z' in provider.prompts[0]


def test_chat_controller_includes_metadata_only_files_with_disclosure(tmp_path):
    chat, calls, provider = rig(tmp_path, {'status': 'ok', 'results': [], 'coverage': {'complete': True}})
    chat.service_factory().related_metadata = lambda q, exclude_ids=(), limit=5: [{
        'fileId': 'pdf1',
        'name': 'Resultado Assessment - Camedics.pdf',
        'path': ['CAMEDICS', 'Assessment'],
        'url': 'https://drive.google.com/file/d/pdf1/view',
        'version': '1',
        'mimeType': 'application/pdf',
        'formatLabel': 'PDF',
        'modifiedTime': '2026-06-02T11:46:46Z',
    }]
    chat.send('Procure Camedics Assessment')
    state = finished(chat)
    answer = state['messages'][-1]
    assert len(provider.prompts) == 1
    assert 'metadataOnlyFiles' in provider.prompts[0]
    assert answer['sources'][0]['contentRead'] is False
    assert answer['sources'][0]['formatLabel'] == 'PDF'
    assert answer['coverage']['complete'] is False
    assert 'não peça para reconectar Google' in provider.prompts[0]


def test_chat_controller_asks_reconnect_only_when_workspace_scope_missing(tmp_path):
    chat, calls, provider = rig(tmp_path, {'status': 'ok', 'results': [], 'coverage': {'complete': True}})
    chat.service_factory().related_metadata = lambda q, exclude_ids=(), limit=5: [{
        'fileId': 'sheet1',
        'name': 'Plano WAF',
        'path': ['CAMEDICS'],
        'url': 'https://docs.google.com/spreadsheets/d/sheet1/edit',
        'version': '1',
        'mimeType': 'application/vnd.google-apps.spreadsheet',
        'formatLabel': 'Google Sheets',
        'authorizedForContent': False,
    }]
    chat.send('Procure Plano WAF')
    finished(chat)
    assert 'needsAuthorization=true' in provider.prompts[0]


def test_load_more_paginates_next_documents_and_excludes_seen_ids(tmp_path):
    from documenta_works.chat_controller import ChatController, ChatError
    paths = resolve_paths(tmp_path, 'linux')
    search_calls = []
    meta_excludes = []

    def doc_item(fid, name):
        return {
            'status': 'ok', 'contentRead': True, 'liveDriveAccessChecked': True,
            'text': f'Conteudo de {name}.',
            'source': {'fileId': fid, 'name': name, 'path': ['Saga'],
                       'webViewLink': f'https://docs.google.com/document/d/{fid}/edit', 'version': '1'},
            'readAt': '2026-11-16T12:00:00+00:00',
        }

    def search_context(query, offset=0):
        search_calls.append((query, offset))
        if offset == 0:
            return {
                'status': 'ok', 'coverage': {'complete': False},
                'results': [doc_item(f'f{i}', f'Doc {i}') for i in range(1, 6)],
                'pagination': {'offset': 0, 'limit': 5, 'nextOffset': 5, 'totalCandidates': 8},
            }
        return {
            'status': 'ok', 'coverage': {'complete': True},
            'results': [doc_item(f'f{i}', f'Doc {i}') for i in range(6, 9)],
            'pagination': {'offset': 5, 'limit': 5, 'nextOffset': None, 'totalCandidates': 8},
        }

    def related_metadata(query, exclude_ids=(), limit=5):
        meta_excludes.append(set(exclude_ids))
        return []

    service = SimpleNamespace(context={'account_id': 'a', 'root_id': 'r'},
                              search_context=search_context, related_metadata=related_metadata)
    provider = Provider()
    chat = ChatController(paths=paths, service_factory=lambda: service,
                          provider_factory=lambda: provider,
                          journal_factory=lambda: RequestJournal(paths.logs / 'requests'))
    chat.send('Resumo dos próximos passos da Saga')
    first = finished(chat)['messages'][-1]
    assert first['pagination'] == {
        'offset': 0, 'limit': 5, 'nextOffset': 5, 'totalCandidates': 8, 'shownCount': 5, 'maxSources': 8,
    }
    assert len(first['sources']) == 5
    chat.load_more(first['id'])
    state = finished(chat)
    assert len(state['messages']) == 4
    assert state['messages'][-2]['text'] == 'Ler os próximos 3 documentos (6–8 de até 8)'
    second = state['messages'][-1]
    assert second['pagination'] == {
        'offset': 5, 'limit': 5, 'nextOffset': None, 'totalCandidates': 8, 'shownCount': 8,
    }
    assert len(second['sources']) == 3
    assert search_calls == [('Resumo dos próximos passos da Saga', 0), ('Resumo dos próximos passos da Saga', 5)]
    assert meta_excludes[0] == {f'f{i}' for i in range(1, 6)}
    assert meta_excludes[1] == {f'f{i}' for i in range(1, 9)}
    assert 'batchOffset' in provider.prompts[1]
    assert 'Resumo dos próximos passos da Saga' in provider.prompts[1]
    assert 'Doc 6' in provider.prompts[1]
    # Reusing an already consumed or finished page fails closed.
    for bad_id in (first['id'], second['id'], 'missing'):
        with pytest.raises(ChatError) as err:
            chat.load_more(bad_id)
        assert err.value.code == 'invalid_request'


def test_followup_passes_previous_sources_as_priority_ids_and_reads_10_when_supported(tmp_path):
    from documenta_works.chat_controller import ChatController
    paths = resolve_paths(tmp_path, 'linux')
    recorded = []

    def search_context(query, client='', limit=5, offset=0, priority_ids=()):
        recorded.append({'query': query, 'limit': limit, 'offset': offset, 'priority_ids': tuple(priority_ids)})
        return {
            'status': 'ok', 'coverage': {'complete': True},
            'results': [{
                'status': 'ok', 'contentRead': True, 'liveDriveAccessChecked': True,
                'text': 'Prazo de 30 dias úteis.',
                'source': {'fileId': 'seg_doc', 'name': 'Intelbras Segurança', 'path': ['Intelbras'],
                           'webViewLink': 'https://docs.google.com/document/d/seg_doc/edit', 'version': '1'},
                'readAt': '2026-11-16T12:00:00+00:00',
            }],
        }

    service = SimpleNamespace(context={'account_id': 'a', 'root_id': 'r'}, search_context=search_context)
    provider = Provider()
    chat = ChatController(paths=paths, service_factory=lambda: service,
                          provider_factory=lambda: provider,
                          journal_factory=lambda: RequestJournal(paths.logs / 'requests'))
    chat.send('Alterações de segurança da Intelbras')
    finished(chat)
    chat.send('Qual o prazo?')
    finished(chat)
    assert recorded[0]['limit'] == 10
    assert recorded[0]['priority_ids'] == ()
    assert recorded[1]['limit'] == 10
    assert recorded[1]['priority_ids'] == ('seg_doc',)


def test_auto_expands_next_batch_when_first_answer_reports_not_found(tmp_path):
    from documenta_works.chat_controller import ChatController
    paths = resolve_paths(tmp_path, 'linux')
    offsets = []

    def doc_item(fid, name):
        return {
            'status': 'ok', 'contentRead': True, 'liveDriveAccessChecked': True,
            'text': f'Trecho {name}.',
            'source': {'fileId': fid, 'name': name, 'path': ['Intelbras'],
                       'webViewLink': f'https://docs.google.com/document/d/{fid}/edit', 'version': '1'},
            'readAt': '2026-11-16T12:00:00+00:00',
        }

    def search_context(query, client='', limit=5, offset=0, priority_ids=()):
        offsets.append(offset)
        if offset == 0:
            return {
                'status': 'partial', 'coverage': {'complete': False},
                'results': [doc_item('d1', 'Slide Geral')],
                'pagination': {'offset': 0, 'limit': limit, 'nextOffset': 10, 'totalCandidates': 15},
            }
        return {
            'status': 'ok', 'coverage': {'complete': True},
            'results': [doc_item('d2', 'Intelbras Segurança')],
            'pagination': {'offset': 10, 'limit': limit, 'nextOffset': None, 'totalCandidates': 15},
        }

    class TwoPassProvider(Provider):
        async def reply(self, prompt, on_chunk, cancel_event):
            self.prompts.append(prompt)
            if len(self.prompts) == 1:
                text = 'Nos documentos fornecidos não foi encontrado um prazo explícito.'
            else:
                text = 'O prazo definido em [1] é de 30 dias úteis.'
            on_chunk(text)
            return text

    service = SimpleNamespace(context={'account_id': 'a', 'root_id': 'r'}, search_context=search_context)
    provider = TwoPassProvider()
    chat = ChatController(paths=paths, service_factory=lambda: service,
                          provider_factory=lambda: provider,
                          journal_factory=lambda: RequestJournal(paths.logs / 'requests'))
    chat.send('Qual o prazo?')
    state = finished(chat)
    answer = state['messages'][-1]
    assert offsets == [0, 10]
    assert len(provider.prompts) == 2
    assert '30 dias úteis' in answer['text']
    assert answer['sources'][0]['name'] == 'Intelbras Segurança'


def test_auto_expansion_consolidates_prior_batch_evidence_and_followup_preserves_topic(tmp_path):
    from documenta_works.chat_controller import ChatController
    paths = resolve_paths(tmp_path, 'linux')
    recorded = []

    def doc_item(fid, name, text, version='1'):
        return {
            'status': 'ok', 'contentRead': True, 'liveDriveAccessChecked': True,
            'text': text,
            'source': {'fileId': fid, 'name': name, 'path': ['Clientes - Documentação Técnica', 'Intelbras'],
                       'webViewLink': f'https://docs.google.com/document/d/{fid}/edit', 'version': version},
            'readAt': '2026-11-16T12:00:00+00:00',
        }

    def search_context(query, client='', limit=10, offset=0, priority_ids=()):
        recorded.append({'query': query, 'client': client, 'offset': offset, 'priority_ids': tuple(priority_ids)})
        if offset == 0:
            return {
                'status': 'partial', 'coverage': {'complete': False},
                'results': [
                    doc_item('d_acoes', 'Resultado Assessment Intelbras', 'Ações: ativar MFA no root e rotacionar chaves IAM.'),
                    doc_item('d_comum', 'Escopo Geral Intelbras', 'Contexto geral da conta.'),
                ],
                'pagination': {'offset': 0, 'limit': limit, 'nextOffset': 10, 'totalCandidates': 15},
            }
        return {
            'status': 'ok', 'coverage': {'complete': True},
            'results': [
                doc_item('d_prazos', 'Intelbras Segurança', 'Prazos: 30 dias úteis sem impacto e 90 dias úteis com impacto.'),
                doc_item('d_comum', 'Escopo Geral Intelbras', 'Contexto geral da conta.'),
            ],
            'pagination': {'offset': 10, 'limit': limit, 'nextOffset': None, 'totalCandidates': 15},
        }

    class ConsolidatingProvider(Provider):
        async def reply(self, prompt, on_chunk, cancel_event):
            self.prompts.append(prompt)
            if len(self.prompts) == 1:
                text = (
                    'As alterações de segurança identificadas no documento [1] incluem ativar MFA nas contas root, '
                    'remover chaves de acesso antigas, revisar permissões administrativas do IAM, bloquear buckets S3 '
                    'públicos e habilitar criptografia em volumes EBS e instâncias RDS da organização. '
                    'Entretanto, os prazos específicos de execução para cada uma dessas ações não foram encontrados '
                    'nos trechos lidos até o momento.'
                )
            else:
                text = 'Os prazos são 30 e 90 dias úteis [1] para as ações de MFA e IAM [2].'
            on_chunk(text)
            return text

    service = SimpleNamespace(
        context={'account_id': 'a', 'root_id': 'r'},
        chat_clients=lambda q: ['Intelbras'] if 'intelbras' in q.lower() else [],
        search_context=search_context,
    )
    provider = ConsolidatingProvider()
    chat = ChatController(paths=paths, service_factory=lambda: service,
                          provider_factory=lambda: provider,
                          journal_factory=lambda: RequestJournal(paths.logs / 'requests'))

    # Turn 1: auto-expands when "não foram encontrados" appears at the end of a >350-char partial answer,
    # and consolidates d_prazos [1], d_comum [2], d_acoes [3] without duplicate fileIds.
    chat.send('Quais foram as alterações de segurança oferecidas para Intelbras e seus prazos?')
    state = finished(chat)
    first_answer = state['messages'][-1]
    assert [r['offset'] for r in recorded] == [0, 10]
    assert [s['name'] for s in first_answer['sources']] == [
        'Intelbras Segurança', 'Escopo Geral Intelbras', 'Resultado Assessment Intelbras',
    ]
    assert [s['number'] for s in first_answer['sources']] == [1, 2, 3]
    second_payload = json.loads(provider.prompts[1].splitlines()[-1])
    assert [d['name'] for d in second_payload['documents']] == [
        'Intelbras Segurança', 'Escopo Geral Intelbras', 'Resultado Assessment Intelbras',
    ]
    assert [d['number'] for d in second_payload['documents']] == [1, 2, 3]

    # Turn 2: short anaphoric follow-up.
    chat.send('E quais foram os custos estimados para essas mudanças?')
    finished(chat)

    # Turn 3: long follow-up (> 160 chars) without repeating "Intelbras" or "segurança"
    # must still preserve the topic anchor ("alterações de segurança") and consolidated priority_ids.
    long_followup = (
        'Para cada uma dessas mudanças citadas anteriormente, detalhe também quem ficou como '
        'responsável técnico pela execução e como deve ser feito o acompanhamento semanal.'
    )
    assert len(long_followup) > 160
    chat.send(long_followup)
    finished(chat)
    last_call = recorded[-1]
    assert last_call['client'] == 'Intelbras'
    assert 'segurança' in last_call['query'].lower()
    assert set(last_call['priority_ids']) == {'d_acoes', 'd_comum', 'd_prazos'}


def test_coverage_reports_distinct_reasons_and_specific_messages(tmp_path):
    # Case 1: more_candidates with pagination nextOffset
    paginated = result('partial')
    paginated['coverage'] = {'complete': False, 'reasons': ['more_candidates']}
    paginated['pagination'] = {'offset': 0, 'limit': 10, 'nextOffset': 10, 'totalCandidates': 18}
    chat, _, _ = rig(tmp_path / 'more', paginated)
    chat.send('Quais os documentos do cliente?')
    cov_more = finished(chat)['messages'][-1]['coverage']
    assert cov_more['complete'] is False
    assert 'more_candidates' in cov_more['reasons']
    assert 'Ler próximos documentos' in cov_more['message']

    # Case 2: metadata_only_files
    chat_meta, _, _ = rig(tmp_path / 'meta', {'status': 'ok', 'results': [], 'coverage': {'complete': True}})
    chat_meta.service_factory().related_metadata = lambda q, exclude_ids=(), limit=5: [{
        'fileId': 'pdf1', 'name': 'Assessment.pdf', 'path': ['Cliente'],
        'url': 'https://drive.google.com/file/d/pdf1/view', 'version': '1',
        'mimeType': 'application/pdf', 'formatLabel': 'PDF',
    }]
    chat_meta.send('Procure Assessment')
    cov_meta = finished(chat_meta)['messages'][-1]['coverage']
    assert cov_meta['complete'] is False
    assert cov_meta['reasons'] == ['metadata_only_files']
    assert 'metadados consultados' in cov_meta['message']

    # Case 3: index_stale
    stale = result('partial')
    stale['coverage'] = {'complete': False, 'reasons': ['index_stale']}
    chat_stale, _, _ = rig(tmp_path / 'stale', stale)
    chat_stale.send('Como recuperar backup?')
    cov_stale = finished(chat_stale)['messages'][-1]['coverage']
    assert cov_stale['complete'] is False
    assert cov_stale['reasons'] == ['index_stale']
    assert 'índice local está parcial ou desatualizado' in cov_stale['message']

    # Case 4: read_failure
    failed_read = result('partial')
    failed_read['coverage'] = {'complete': False, 'reasons': ['read_failure']}
    chat_fail, _, _ = rig(tmp_path / 'fail', failed_read)
    chat_fail.send('Como recuperar backup?')
    cov_fail = finished(chat_fail)['messages'][-1]['coverage']
    assert cov_fail['complete'] is False
    assert cov_fail['reasons'] == ['read_failure']
    assert 'não puderam ser lidos ou validados' in cov_fail['message']




def test_client_clarification_resumes_original_question(tmp_path):
    chat, _, provider = rig(tmp_path)
    service = chat.service_factory()
    service.chat_clients = lambda q: ['Grupo SAGA'] if q == 'Grupo Saga' else ['Grupo SAGA', 'Outro']
    calls = []
    def search(query, client='', **kwargs):
        calls.append((query, client))
        return result()
    service.search_context = search
    question = 'Como está a arquitetura atual do ambiente Analytics do grupo saga?'
    chat.send(question)
    assert finished(chat)['error']['code'] == 'client_ambiguous'
    chat.send('Grupo Saga')
    assert finished(chat)['messages'][-1]['status'] == 'complete'
    assert calls == [(question, 'Grupo SAGA')]
    payload = json.loads(provider.prompts[-1].split('\n', 1)[1])
    assert payload['question'] == question


def test_pdf_missing_scope_requests_reconnect(tmp_path):
    from documenta_works.chat_controller import _metadata_sources
    _, metadata = _metadata_sources([{'fileId': 'pdf1', 'name': 'Arquitetura Analytics',
        'path': ['Grupo SAGA'], 'url': 'https://drive.google.com/file/d/pdf1/view',
        'version': '1', 'mimeType': 'application/pdf', 'authorizedForContent': False}], 0)
    assert metadata[0]['needsAuthorization'] is True


@pytest.mark.parametrize('action', ['clear', 'account_change', 'new_question'])
def test_pending_clarification_does_not_leak_into_new_context(tmp_path, action):
    chat, _, _ = rig(tmp_path)
    service = chat.service_factory()
    service.chat_clients = lambda q: ['Grupo SAGA', 'Outro'] if 'Analytics' in q else ['Grupo SAGA']
    calls = []
    def search(query, client='', **kwargs):
        calls.append(query)
        return result()
    service.search_context = search
    chat.send('Como está Analytics?')
    finished(chat)
    if action == 'clear':
        chat.clear()
    elif action == 'account_change':
        service.context['account_id'] = 'new-account'
    question = 'Grupo SAGA' if action != 'new_question' else 'Quais os custos do Grupo SAGA?'
    chat.send(question)
    finished(chat)
    assert calls == [question]
