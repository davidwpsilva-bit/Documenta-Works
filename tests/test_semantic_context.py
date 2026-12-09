import json

import pytest

from documenta_works.search import AuthorizedSearch
from documenta_works.sync import sync_inventory
from test_agent_sync_access import FakeDrive, context


class MemoryStore:
    def __init__(self):
        self.state = {'schemaVersion': 1, 'model': 'synthetic-semantic', 'dimension': 2,
                      'documents': {}, 'cursor': 0, 'inventoryStamp': ''}

    def load(self):
        return json.loads(json.dumps(self.state))

    def save(self, state):
        self.state = json.loads(json.dumps(state))


class Embeddings:
    fingerprint = 'synthetic-semantic'
    dimension = 2

    def chunks(self, text):
        return [{'offset': start, 'length': len(text[start:start + 400]), 'text': text[start:start + 400]}
                for start in range(0, len(text), 400)]

    def embed(self, texts):
        return [[1.0, 0.0] if any(t in text.lower() for t in ['recuperar', 'restauração', 'backup']) else [0.0, 1.0] for text in texts]


def rig(tmp_path):
    from documenta_works.semantic_context import SemanticContext
    api = FakeDrive()
    api.items['f1']['mimeType'] = 'application/vnd.google-apps.document'
    api.items['f1']['name'] = 'Procedimento 42'
    api.items['f2'] = dict(api.items['f1'], id='f2', name='Procedimento 99', webViewLink='https://docs.google.com/document/d/f2/edit')
    texts = {'f1': 'Restauração de backup do PostgreSQL após exclusão acidental.', 'f2': 'Férias e reembolso de transporte da equipe.'}
    reads = []
    def read(fid):
        reads.append(fid)
        return {'documentId': fid, 'body': {'content': [
            {'paragraph': {'elements': [{'textRun': {'content': texts[fid]}}]}}
        ]}}
    api.read_document = read
    api.search_content = lambda *args, **kwargs: pytest.fail('Semantic retrieval must not use lexical discovery')
    sync_inventory(api, context(), tmp_path)
    service = AuthorizedSearch(api, context(), tmp_path)
    store = MemoryStore()
    semantic = SemanticContext(service, store, lambda: Embeddings())
    return api, texts, reads, service, store, semantic


def test_semantic_search_without_matching_words_or_title(tmp_path):
    api, texts, reads, service, store, semantic = rig(tmp_path)
    prepared = semantic.prepare(100)
    assert prepared['status'] == 'complete'
    reads.clear()
    result = semantic.search('Como recuperar os dados apagados?')
    assert result['status'] == 'ok'
    assert result['basis'] == 'local_semantic_embeddings'
    assert result['results'][0]['source']['fileId'] == 'f1'
    assert 'Restauração' in result['results'][0]['text']
    assert result['results'][0]['source']['webViewLink']
    assert reads == ['f1']
    assert 'backup' not in json.dumps(store.state).lower()
    assert 'Restauração' not in json.dumps(store.state)


def test_many_chunks_from_one_document_do_not_hide_other_candidates(tmp_path):
    api, texts, reads, service, store, semantic = rig(tmp_path)
    texts['f1'] = 'backup ' * 4000
    texts['f2'] = 'Prazos para alterações de segurança.'
    semantic.prepare(100)
    # The long document scores higher, but the second document is also relevant.
    for chunk in store.state['documents']['f2']['chunks']:
        chunk['vector'] = [0.8, 0.6]
    result = semantic.search('Como recuperar dados?', limit=5)
    assert {item['source']['fileId'] for item in result['results']} == {'f1', 'f2'}


def test_client_scope_filters_semantic_and_metadata_sources(tmp_path):
    api, texts, reads, service, store, semantic = rig(tmp_path)
    api.items['client']['name'] = 'Intelbras'
    api.items['netcred'] = dict(api.items['client'], id='netcred', name='Netcred')
    api.items['f2']['parents'] = ['netcred']
    api.items['f1']['name'] = api.items['f2']['name'] = 'Alterações de segurança backup'
    texts['f2'] = 'Restauração de backup da Netcred.'
    sync_inventory(api, context(), tmp_path)
    assert service.chat_clients('Prazos da intelbras?') == ['Intelbras']
    assert service.chat_clients('Responsáveis de Intelbras e Netcred?') == ['Intelbras', 'Netcred']
    assert service.chat_clients('Para cada alteração de segurança citada, informe o responsável.') == []
    semantic.prepare(100)
    result = semantic.search('Como recuperar backup?', client='Intelbras')
    assert [x['source']['fileId'] for x in result['results']] == ['f1']
    metadata = service.related_metadata('Alterações de segurança backup', client='Intelbras')
    assert [x['fileId'] for x in metadata] == ['f1']
    assert service.related_metadata('Alterações de segurança backup', client='Inexistente') == []
    api.denied.add('client')
    assert service.related_metadata('Alterações de segurança backup', client='Intelbras') == []


def test_index_required_without_silent_keyword_fallback(tmp_path):
    api, texts, reads, service, store, semantic = rig(tmp_path)
    assert semantic.search('Como recuperar dados?')['status'] == 'semantic_index_not_ready'
    assert not reads


def test_incremental_batches_resume_and_skip_unchanged_embeddings(tmp_path):
    api, texts, reads, service, store, semantic = rig(tmp_path)
    assert semantic.prepare(1)['status'] == 'partial'
    assert semantic.prepare(1)['status'] == 'complete'
    reads.clear()
    semantic.prepare(100)
    assert not reads
    api.items['f1']['version'] = '2'
    texts['f1'] = 'Restauração de backup revisada.'
    sync_inventory(api, context(), tmp_path)
    semantic.prepare(100)
    assert reads == ['f1']


@pytest.mark.parametrize('failure', ['revoke', 'move', 'account'])
def test_stale_or_unauthorized_vectors_never_expose_excerpt(tmp_path, failure):
    api, texts, reads, service, store, semantic = rig(tmp_path)
    semantic.prepare(100)
    if failure == 'revoke':
        api.denied.add('client')
    elif failure == 'move':
        api.items['f1']['parents'] = ['outside']
    else:
        api.identity = lambda: 'other'
    result = semantic.search('Como recuperar dados?')
    assert not result['results']
    assert 'Restauração' not in json.dumps(result)


def test_changed_live_version_is_reread_without_reusing_indexed_passages(tmp_path):
    api, texts, reads, service, store, semantic = rig(tmp_path)
    semantic.prepare(100)
    api.items['f1']['version'] = '2'
    texts['f1'] = 'O prazo atualizado para alterações de segurança é 30 de novembro.'
    result = semantic.search('Como recuperar dados?')
    assert result['results'][0]['source']['version'] == '2'
    assert '30 de novembro' in result['results'][0]['text']
    assert 'Restauração' not in result['results'][0]['text']


def test_changed_chunk_hash_without_version_change_is_not_released(tmp_path):
    api, texts, reads, service, store, semantic = rig(tmp_path)
    semantic.prepare(100)
    texts['f1'] = 'Texto alterado sem corresponder ao vetor.'
    assert not semantic.search('Como recuperar dados?')['results']


def test_removed_inventory_entries_are_purged_and_not_searched(tmp_path):
    api, texts, reads, service, store, semantic = rig(tmp_path)
    semantic.prepare(100)
    path = tmp_path / 'inventory_latest.json'
    data = json.loads(path.read_text())
    data['files'] = [f for f in data['files'] if f['id'] != 'f1']
    path.write_text(json.dumps(data))
    assert not semantic.search('Como recuperar dados?')['results']
    semantic.prepare(100)
    assert 'f1' not in store.state['documents']


def test_invalid_client_and_corrupt_vectors_are_blocked(tmp_path):
    api, texts, reads, service, store, semantic = rig(tmp_path)
    assert semantic.search('?', client='!!!')['status'] == 'invalid_request'
    semantic.prepare(100)
    store.state['documents']['f1']['chunks'][0]['vector'] = [float('nan'), 0]
    result = semantic.search('Como recuperar dados?')
    assert not result['results']


def test_index_rechecks_access_after_embedding_before_saving(tmp_path):
    api, texts, reads, service, store, semantic = rig(tmp_path)
    embedder = Embeddings()
    def embed(batch):
        api.denied.add('client')
        return [[1, 0] for text in batch]
    embedder.embed = embed
    semantic.embedding_factory = lambda: embedder
    result = semantic.prepare(100)
    assert result['status'] != 'complete'
    assert not store.state['documents']


def test_changed_document_outside_ranking_marks_coverage_partial(tmp_path):
    api, texts, reads, service, store, semantic = rig(tmp_path)
    semantic.prepare(100)
    api.items['f2']['version'] = '2'
    texts['f2'] = 'Restauração de backup adicional relevante.'
    result = semantic.search('Como recuperar dados?')
    assert result['status'] == 'partial' and not result['coverage']['complete']


def test_resume_does_not_complete_with_old_version_from_earlier_batch(tmp_path):
    api, texts, reads, service, store, semantic = rig(tmp_path)
    assert semantic.prepare(1)['status'] == 'partial'
    api.items['f1']['version'] = '2'
    texts['f1'] = 'Restauração de backup revisada.'
    sync_inventory(api, context(), tmp_path)
    assert semantic.prepare(1)['status'] == 'partial'
    assert semantic.prepare(100)['status'] == 'complete'
    assert store.state['documents']['f1']['version'] == '2'


def test_transient_failure_preserves_previous_vectors(tmp_path):
    api, texts, reads, service, store, semantic = rig(tmp_path)
    semantic.prepare(100)
    previous = json.loads(json.dumps(store.state['documents']['f2']))
    api.items['f2']['version'] = '2'
    texts['f2'] = 'Texto revisado para a versão 2.'
    sync_inventory(api, context(), tmp_path)
    api.denied.add('f2')
    assert semantic.prepare(100)['status'] == 'partial'
    assert store.state['documents']['f2'] == previous
    api.denied.clear()
    assert semantic.prepare(100)['status'] == 'complete'


def test_model_input_limit_is_reported_as_query_error_not_missing_index(tmp_path):
    api, texts, reads, service, store, semantic = rig(tmp_path)
    semantic.prepare(100)
    class InputTooLong(Exception):
        code = 'invalid_input'
    def reject(texts):
        raise InputTooLong()
    semantic.model().embed = reject
    assert semantic.search('Pergunta longa demais para o tokenizador')['status'] == 'invalid_request'


def test_inventory_cursor_restarts_when_previously_saved_version_changes(tmp_path):
    api, texts, reads, service, store, semantic = rig(tmp_path)
    assert semantic.prepare(1)['status'] == 'partial'
    old_stamp = store.state['inventoryStamp']
    api.items['f1']['version'] = '2'
    texts['f1'] = 'Restauração de backup revisada.'
    sync_inventory(api, context(), tmp_path)
    reads.clear()
    result = semantic.prepare(1)
    assert result['status'] == 'partial'
    assert result['pendingDocuments'] == 1
    assert reads == ['f1']
    assert store.state['inventoryStamp'] != old_stamp
    assert semantic.prepare(1)['status'] == 'complete'
    assert store.state['documents']['f1']['version'] == '2'


def test_prepare_reports_real_progress_without_document_text(tmp_path):
    *_, semantic = rig(tmp_path)
    events = []
    result = semantic.prepare(1, progress=events.append)
    assert result['status'] == 'partial'
    assert events[0]['phase'] == 'inventory'
    assert any(e['phase'] == 'embedding' and e['chunksTotal'] > 0 for e in events)
    saved = [e for e in events if e['phase'] == 'saved']
    assert saved[-1]['processed'] == 1 and saved[-1]['total'] == 2
    assert 'Restauração' not in json.dumps(events)
    assert 'Procedimento' not in json.dumps(events)


def test_advisory_semantic_lock_survives_interrupted_process(tmp_path):
    from documenta_works.sync_checkpoint import checkpoint_lock
    *_, semantic = rig(tmp_path)
    path = tmp_path / '.semantic.lock'
    with checkpoint_lock(path):
        assert semantic.prepare(1)['status'] == 'semantic_index_locked'
    assert path.is_file()
    assert semantic.prepare(1)['status'] == 'partial'


def test_folder_cache_deduplicates_ancestor_calls_across_parallel_candidates(tmp_path):
    from documenta_works.semantic_context import SemanticContext
    api = FakeDrive()
    api.items['container'] = {'id': 'container', 'name': 'Clientes - Documentação Técnica',
                              'mimeType': 'application/vnd.google-apps.folder', 'parents': ['root']}
    api.items['saga'] = {'id': 'saga', 'name': 'Grupo SAGA',
                         'mimeType': 'application/vnd.google-apps.folder', 'parents': ['container']}
    texts = {}
    for idx in range(1, 5):
        fid = f's{idx}'
        api.items[fid] = {
            'id': fid, 'name': f'Doc {idx}', 'mimeType': 'application/vnd.google-apps.document',
            'parents': ['saga'], 'version': '1', 'modifiedTime': f'2026-11-0{idx}T10:00:00Z',
            'webViewLink': f'https://docs.google.com/document/d/{fid}/edit',
        }
        texts[fid] = f'Restauração de backup {idx}.'
    api.items['f1']['mimeType'] = 'application/vnd.google-apps.document'
    texts['f1'] = 'Férias da equipe.'
    api.read_document = lambda fid: {'documentId': fid, 'body': {'content': [
        {'paragraph': {'elements': [{'textRun': {'content': texts[fid]}}]}}
    ]}}
    sync_inventory(api, context(), tmp_path)
    service = AuthorizedSearch(api, context(), tmp_path)
    store = MemoryStore()
    semantic = SemanticContext(service, store, lambda: Embeddings())
    assert semantic.prepare(100)['status'] == 'complete'
    api.calls.clear()
    result = semantic.search('Como recuperar backup?', limit=4)
    assert len(result['results']) == 4
    # 1 fetch in pre-check + 1 fetch in final revalidation (instead of 4 * 3 = 12).
    assert api.calls.count('saga') <= 2
    assert api.calls.count('container') <= 2


def test_folder_and_recency_query_orders_matching_folder_by_modified_time(tmp_path):
    from documenta_works.semantic_context import SemanticContext
    api = FakeDrive()
    api.items['saga'] = {'id': 'saga', 'name': 'Grupo SAGA',
                         'mimeType': 'application/vnd.google-apps.folder', 'parents': ['root']}
    api.items['f1']['mimeType'] = 'application/vnd.google-apps.document'
    api.items['f1']['modifiedTime'] = '2026-11-15T12:00:00Z'
    api.items['old_saga'] = {
        'id': 'old_saga', 'name': 'Switch-role', 'mimeType': 'application/vnd.google-apps.document',
        'parents': ['saga'], 'version': '1', 'modifiedTime': '2026-01-02T10:00:00Z',
        'webViewLink': 'https://docs.google.com/document/d/old_saga/edit',
    }
    api.items['new_saga'] = {
        'id': 'new_saga', 'name': 'Relatório de Incidentes', 'mimeType': 'application/vnd.google-apps.document',
        'parents': ['saga'], 'version': '1', 'modifiedTime': '2026-11-10T19:00:00Z',
        'webViewLink': 'https://docs.google.com/document/d/new_saga/edit',
    }
    texts = {
        'f1': 'Restauração de backup.',
        'old_saga': 'Configuração antiga de acesso.',
        'new_saga': 'Instruções de trabalho recentes.',
    }
    api.read_document = lambda fid: {'documentId': fid, 'body': {'content': [
        {'paragraph': {'elements': [{'textRun': {'content': texts[fid]}}]}}
    ]}}
    sync_inventory(api, context(), tmp_path)
    service = AuthorizedSearch(api, context(), tmp_path)
    semantic = SemanticContext(service, MemoryStore(), lambda: Embeddings())
    assert semantic.prepare(100)['status'] == 'complete'

    for query in ('Procure as documentações recentes do grupo saga', 'documentações recentes da saga'):
        result = semantic.search(query, limit=5)
        ids = [item['source']['fileId'] for item in result['results']]
        assert ids == ['new_saga', 'old_saga']


def test_budget_exceeded_sets_flag_for_caller(tmp_path):
    from documenta_works.operation_budget import BudgetExceeded
    api, texts, reads, service, store, semantic = rig(tmp_path)
    semantic.prepare(100)
    def raise_budget(*args, **kwargs):
        raise BudgetExceeded()
    api.read_document = raise_budget
    result = semantic.search('Como recuperar dados?')
    assert result['status'] == 'partial'
    assert result['results'] == []
    assert result['budgetExceeded'] is True


def test_legacy_docs_only_token_skips_unauthorized_sheets_and_slides(tmp_path):
    from documenta_works.document_content import DOC_SCOPE, SHEET_MIME, SLIDE_MIME
    from documenta_works.semantic_context import SemanticContext
    api = FakeDrive()
    api.credentials = type('Creds', (), {'granted_scopes': [DOC_SCOPE]})()
    api.items['f1']['mimeType'] = 'application/vnd.google-apps.document'
    api.items['s1'] = {
        'id': 's1', 'name': 'Planilha WAF', 'mimeType': SHEET_MIME,
        'parents': ['client'], 'version': '1',
        'webViewLink': 'https://docs.google.com/spreadsheets/d/s1/edit',
    }
    api.items['p1'] = {
        'id': 'p1', 'name': 'Deck WAF', 'mimeType': SLIDE_MIME,
        'parents': ['client'], 'version': '1',
        'webViewLink': 'https://docs.google.com/presentation/d/p1/edit',
    }
    api.read_document = lambda fid: {'documentId': fid, 'body': {'content': [
        {'paragraph': {'elements': [{'textRun': {'content': 'Restauração de backup.'}}]}}
    ]}}
    sync_inventory(api, context(), tmp_path)
    service = AuthorizedSearch(api, context(), tmp_path)
    semantic = SemanticContext(service, MemoryStore(), lambda: Embeddings())
    prep = semantic.prepare(100)
    assert prep['status'] == 'complete'
    assert prep['indexedDocuments'] == 1
    assert 'reconexão Google' in prep['message']


def test_indexes_and_searches_google_sheets_and_slides(tmp_path):
    from documenta_works.document_content import SHEET_MIME, SLIDE_MIME
    from documenta_works.semantic_context import SemanticContext
    api = FakeDrive()
    api.items['f1']['mimeType'] = SHEET_MIME
    api.items['f1']['name'] = 'Plano WAF'
    api.items['f1']['webViewLink'] = 'https://docs.google.com/spreadsheets/d/f1/edit'
    api.items['p1'] = {
        'id': 'p1', 'name': 'Apresentação Backup', 'mimeType': SLIDE_MIME,
        'parents': ['client'], 'version': '1',
        'webViewLink': 'https://docs.google.com/presentation/d/p1/edit',
    }
    api.read_spreadsheet = lambda fid: {
        'spreadsheetId': fid,
        'sheets': [{'properties': {'title': 'WAF'}, 'data': [{'rowData': [
            {'values': [{'formattedValue': 'Restauração de backup validada'}]}
        ]}]}],
    }
    api.read_presentation = lambda fid: {
        'presentationId': fid,
        'slides': [{'pageElements': [{'shape': {'text': {'textElements': [
            {'textRun': {'content': 'Férias e reembolso'}}
        ]}}}]}],
    }
    sync_inventory(api, context(), tmp_path)
    service = AuthorizedSearch(api, context(), tmp_path)
    semantic = SemanticContext(service, MemoryStore(), lambda: Embeddings())
    assert semantic.prepare(100)['status'] == 'complete'
    res = semantic.search('Como recuperar backup?')
    assert res['status'] == 'ok'
    assert res['results'][0]['source']['fileId'] == 'f1'
    assert res['results'][0]['source']['formatLabel'] == 'Google Sheets'


def test_related_metadata_finds_pasted_folder_and_other_formats_verified(tmp_path):
    api = FakeDrive()
    api.items['camedics'] = {'id': 'camedics', 'name': 'CAMEDICS',
                              'mimeType': 'application/vnd.google-apps.folder', 'parents': ['root']}
    api.items['1poSiYAQBtdHlDPtb1fl9ltmqpbQf7UVR'] = {
        'id': '1poSiYAQBtdHlDPtb1fl9ltmqpbQf7UVR', 'name': 'Assessment Gratuito - Dez/2025',
        'mimeType': 'application/vnd.google-apps.folder', 'parents': ['camedics'],
    }
    api.items['pdf1'] = {
        'id': 'pdf1', 'name': 'Resultado Assessment - Camedics [Dez_2025].pdf',
        'mimeType': 'application/pdf', 'parents': ['1poSiYAQBtdHlDPtb1fl9ltmqpbQf7UVR'], 'version': '1',
        'webViewLink': 'https://drive.google.com/file/d/pdf1/view',
    }
    api.items['xlsx1'] = {
        'id': 'xlsx1', 'name': 'Camedics - Plano de ação para adequação ao Well Architected Framework.xlsx',
        'mimeType': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        'parents': ['camedics'], 'version': '2',
        'webViewLink': 'https://drive.google.com/file/d/xlsx1/view',
    }
    sync_inventory(api, context(), tmp_path)
    service = AuthorizedSearch(api, context(), tmp_path)
    by_folder = service.related_metadata('Ver pasta https://drive.google.com/drive/folders/1poSiYAQBtdHlDPtb1fl9ltmqpbQf7UVR', limit=5)
    assert [x['fileId'] for x in by_folder] == ['pdf1']
    assert by_folder[0]['formatLabel'] == 'PDF'
    by_title = service.related_metadata('Camedics - Plano de ação para adequação ao Well Architected Framework', exclude_ids={'f1'}, limit=5)
    assert any(x['fileId'] == 'xlsx1' for x in by_title)
    # Revoked file is never exposed.
    api.denied.add('xlsx1')
    assert all(x['fileId'] != 'xlsx1' for x in service.related_metadata('Camedics - Plano de ação para adequação ao Well Architected Framework', limit=5))


def test_search_expands_read_window_beyond_chunk_length(tmp_path):
    api, texts, reads, service, store, semantic = rig(tmp_path)
    texts['f1'] = 'Restauração de backup.' + (' detalhe importante continuação' * 15)
    assert semantic.prepare(100)['status'] == 'complete'
    # Shrink stored chunk length simulation via custom chunker? Even simpler:
    # rig uses 400-char chunks, so len(texts['f1']) > 400 returns > 400 chars up to 1150!
    res = semantic.search('Como recuperar backup?')
    assert len(res['results'][0]['text']) > 400
    assert 'detalhe importante continuação' in res['results'][0]['text']


def test_search_supports_offset_pagination(tmp_path):
    api, texts, reads, service, store, semantic = rig(tmp_path)
    for idx in range(3, 10):
        fid = f'f{idx}'
        api.items[fid] = {
            'id': fid, 'name': f'Plano Backup {idx}', 'mimeType': 'application/vnd.google-apps.document',
            'parents': ['client'], 'version': '1', 'webViewLink': f'https://docs.google.com/document/d/{fid}/edit',
        }
        texts[fid] = f'Restauração de backup procedimento {idx}.'
    sync_inventory(api, context(), tmp_path)
    assert semantic.prepare(100)['status'] == 'complete'
    page1 = semantic.search('Como recuperar backup?', limit=5, offset=0)
    assert page1['status'] == 'partial'
    assert len(page1['results']) == 5
    assert page1['pagination'] == {'offset': 0, 'limit': 5, 'nextOffset': 5, 'totalCandidates': 8}
    page2 = semantic.search('Como recuperar backup?', limit=5, offset=5)
    assert page2['status'] in {'ok', 'partial'}
    assert len(page2['results']) == 3
    assert page2['pagination'] == {'offset': 5, 'limit': 5, 'nextOffset': None, 'totalCandidates': 8}
    ids1 = {item['source']['fileId'] for item in page1['results']}
    ids2 = {item['source']['fileId'] for item in page2['results']}
    assert ids1.isdisjoint(ids2)
    assert len(ids1 | ids2) == 8


def test_slides_indexes_beyond_10_slides_and_extracts_multi_passages(tmp_path):
    from documenta_works.document_content import SLIDE_MIME
    from documenta_works.semantic_context import SemanticContext
    api = FakeDrive()
    api.items['f1']['mimeType'] = SLIDE_MIME
    api.items['f1']['name'] = 'Kickoff Saga'
    api.items['f1']['webViewLink'] = 'https://docs.google.com/presentation/d/f1/edit'
    slides = []
    for n in range(1, 16):
        if n == 1:
            txt = 'Restauração de backup tópico inicial. ' + ('introdução geral ' * 30)
        elif n == 15:
            txt = 'Restauração de backup conclusão final detalhada no último slide.'
        else:
            txt = f'Slide intermediário {n} apenas contextual ' + ('preenchimento ' * 18)
        slides.append({'pageElements': [{'shape': {'text': {'textElements': [{'textRun': {'content': txt}}]}}}]})
    api.read_presentation = lambda fid: {'presentationId': fid, 'slides': slides}
    sync_inventory(api, context(), tmp_path)
    service = AuthorizedSearch(api, context(), tmp_path)
    semantic = SemanticContext(service, MemoryStore(), lambda: Embeddings())
    prep = semantic.prepare(100)
    assert prep['status'] == 'complete'
    res = semantic.search('Como recuperar backup?')
    assert res['status'] == 'ok'
    text = res['results'][0]['text']
    assert 'tópico inicial' in text
    assert 'último slide' in text
    assert '[...]' in text


def test_recency_query_keeps_relevant_topic_above_newer_off_topic_doc(tmp_path):
    from documenta_works.semantic_context import SemanticContext
    api = FakeDrive()
    api.items['saga'] = {'id': 'saga', 'name': 'Grupo SAGA',
                         'mimeType': 'application/vnd.google-apps.folder', 'parents': ['root']}
    api.items['off_topic_new'] = {
        'id': 'off_topic_new', 'name': 'GMUD EKS', 'mimeType': 'application/vnd.google-apps.document',
        'parents': ['saga'], 'version': '1', 'modifiedTime': '2026-11-15T10:00:00Z',
        'webViewLink': 'https://docs.google.com/document/d/off_topic_new/edit',
    }
    api.items['topic_older'] = {
        'id': 'topic_older', 'name': 'Plano Backup Saga', 'mimeType': 'application/vnd.google-apps.document',
        'parents': ['saga'], 'version': '1', 'modifiedTime': '2026-09-01T10:00:00Z',
        'webViewLink': 'https://docs.google.com/document/d/topic_older/edit',
    }
    texts = {
        'f1': 'Férias.',
        'off_topic_new': 'Atualização recente de cluster sem relação.',
        'topic_older': 'Restauração de backup detalhada do Grupo Saga.',
    }
    api.read_document = lambda fid: {'documentId': fid, 'body': {'content': [
        {'paragraph': {'elements': [{'textRun': {'content': texts[fid]}}]}}
    ]}}
    sync_inventory(api, context(), tmp_path)
    service = AuthorizedSearch(api, context(), tmp_path)
    semantic = SemanticContext(service, MemoryStore(), lambda: Embeddings())
    assert semantic.prepare(100)['status'] == 'complete'
    res = semantic.search('Quais procedimentos recentes de backup do grupo saga?', limit=5)
    assert [r['source']['fileId'] for r in res['results'][:2]] == ['topic_older', 'off_topic_new']


def test_prepare_records_sanitized_failure_reasons(tmp_path):
    api, texts, reads, service, store, semantic = rig(tmp_path)
    api.items['f2']['version'] = 'changed'
    prep = semantic.prepare(100)
    assert prep['status'] == 'partial'
    assert prep['failures'] == 1
    assert prep['failureReasons'] == {'stale_inventory': 1}


def test_folder_query_prioritizes_title_matched_docs_even_if_unindexed_or_offset_far(tmp_path):
    from documenta_works.document_content import SHEET_MIME
    from documenta_works.semantic_context import SemanticContext

    api = FakeDrive()
    api.items['intelbras'] = {'id': 'intelbras', 'name': 'Intelbras',
                              'mimeType': 'application/vnd.google-apps.folder', 'parents': ['root']}
    api.items['mibo'] = {
        'id': 'mibo', 'name': 'Encerramento - Projeto IA - Mibo PRD - Intelbras',
        'mimeType': 'application/vnd.google-apps.document', 'parents': ['intelbras'], 'version': '1',
        'modifiedTime': '2026-08-31T10:00:00Z', 'webViewLink': 'https://docs.google.com/document/d/mibo/edit',
    }
    api.items['estimativa_seg'] = {
        'id': 'estimativa_seg', 'name': 'Estimativa | Escopo Técnico - Intelbras - Ações Segurança',
        'mimeType': SHEET_MIME, 'parents': ['intelbras'], 'version': '1',
        'modifiedTime': '2026-07-01T10:00:00Z', 'webViewLink': 'https://docs.google.com/spreadsheets/d/estimativa_seg/edit',
    }
    api.items['intelbras_seg'] = {
        'id': 'intelbras_seg', 'name': 'Intelbras Segurança',
        'mimeType': 'application/vnd.google-apps.document', 'parents': ['intelbras'], 'version': '1',
        'modifiedTime': '2026-06-01T10:00:00Z', 'webViewLink': 'https://docs.google.com/document/d/intelbras_seg/edit',
    }
    texts = {
        'f1': 'Restauração de backup.',
        'mibo': 'Restauração de backup do projeto IA Mibo PRD.',
        'intelbras_seg': ('Introdução geral do cliente. ' * 160) + 'Prazo das alterações de segurança: 30/11/2026.',
    }
    api.read_document = lambda fid: {'documentId': fid, 'body': {'content': [
        {'paragraph': {'elements': [{'textRun': {'content': texts[fid]}}]}}
    ]}}
    api.read_spreadsheet = lambda fid: {
        'spreadsheetId': fid,
        'sheets': [{'properties': {'title': 'Escopo'}, 'data': [{'rowData': [
            {'values': [{'formattedValue': 'Alterações de segurança previstas'}]}
        ]}]}],
    }
    sync_inventory(api, context(), tmp_path)
    # Fail intelbras_seg on first prepare (simulating pending/unindexed doc), leaving mibo indexed with higher vector score.
    real_read_doc = api.read_document
    def partial_read(fid):
        if fid == 'intelbras_seg':
            raise RuntimeError('transient')
        return real_read_doc(fid)
    api.read_document = partial_read
    service = AuthorizedSearch(api, context(), tmp_path)
    semantic = SemanticContext(service, MemoryStore(), lambda: Embeddings())
    prep = semantic.prepare(100)
    assert prep['status'] == 'partial'
    # Restore live access for search.
    api.read_document = real_read_doc
    res = semantic.search('Quais os prazos das alterações de segurança da Intelbras?', limit=2)
    ids = [item['source']['fileId'] for item in res['results']]
    assert set(ids) == {'intelbras_seg', 'estimativa_seg'}
    seg_doc = next(item for item in res['results'] if item['source']['fileId'] == 'intelbras_seg')
    assert '30/11/2026' in seg_doc['text']


def test_folder_query_reads_live_updated_version_when_index_version_is_stale(tmp_path):
    from documenta_works.semantic_context import SemanticContext

    api = FakeDrive()
    api.items['intelbras'] = {'id': 'intelbras', 'name': 'Intelbras',
                              'mimeType': 'application/vnd.google-apps.folder', 'parents': ['root']}
    api.items['intelbras_seg'] = {
        'id': 'intelbras_seg', 'name': 'Intelbras Segurança',
        'mimeType': 'application/vnd.google-apps.document', 'parents': ['intelbras'], 'version': '146',
        'webViewLink': 'https://docs.google.com/document/d/intelbras_seg/edit',
    }
    texts = {'f1': 'Backup.', 'intelbras_seg': 'Alterações de segurança versão antiga.'}
    api.read_document = lambda fid: {'documentId': fid, 'body': {'content': [
        {'paragraph': {'elements': [{'textRun': {'content': texts[fid]}}]}}
    ]}}
    sync_inventory(api, context(), tmp_path)
    service = AuthorizedSearch(api, context(), tmp_path)
    semantic = SemanticContext(service, MemoryStore(), lambda: Embeddings())
    assert semantic.prepare(100)['status'] == 'complete'

    # Document moves to version 147 in Drive and inventory, while semantic index still holds 146.
    api.items['intelbras_seg']['version'] = '147'
    texts['intelbras_seg'] = 'Prazo final das alterações de segurança: 15/12/2026.'
    sync_inventory(api, context(), tmp_path)
    res = semantic.search('Quais os prazos das alterações de segurança da Intelbras?', limit=5)
    seg = next(item for item in res['results'] if item['source']['fileId'] == 'intelbras_seg')
    assert seg['source']['version'] == '147'
    assert '15/12/2026' in seg['text']


def test_search_respects_priority_ids_for_followup_continuity(tmp_path):
    api, texts, reads, service, store, semantic = rig(tmp_path)
    for idx in range(3, 9):
        fid = f'f{idx}'
        api.items[fid] = {
            'id': fid, 'name': f'Plano {idx}', 'mimeType': 'application/vnd.google-apps.document',
            'parents': ['client'], 'version': '1', 'webViewLink': f'https://docs.google.com/document/d/{fid}/edit',
        }
        texts[fid] = f'Restauração de backup item {idx}.'
    sync_inventory(api, context(), tmp_path)
    assert semantic.prepare(100)['status'] == 'complete'
    res = semantic.search('Qual backup usar?', limit=2, priority_ids=('f8',))
    ids = [item['source']['fileId'] for item in res['results']]
    assert 'f8' in ids


def test_folder_inference_keeps_client_folder_when_generic_subfolder_has_more_words(tmp_path):
    from documenta_works.semantic_context import SemanticContext, _infer_client_fids

    api = FakeDrive()
    api.items['container'] = {'id': 'container', 'name': 'Clientes - Documentação Técnica',
                              'mimeType': 'application/vnd.google-apps.folder', 'parents': ['root']}
    api.items['dpaschoal'] = {'id': 'dpaschoal', 'name': 'DPaschoal',
                              'mimeType': 'application/vnd.google-apps.folder', 'parents': ['container']}
    api.items['nexai'] = {'id': 'nexai', 'name': 'NEX AI',
                          'mimeType': 'application/vnd.google-apps.folder', 'parents': ['container']}
    api.items['nexai_ec'] = {'id': 'nexai_ec', 'name': 'Estrutura de Contas',
                             'mimeType': 'application/vnd.google-apps.folder', 'parents': ['nexai']}
    api.items['prover'] = {'id': 'prover', 'name': 'PROVER',
                           'mimeType': 'application/vnd.google-apps.folder', 'parents': ['container']}
    api.items['prover_ec'] = {'id': 'prover_ec', 'name': 'Estrutura de Contas',
                              'mimeType': 'application/vnd.google-apps.folder', 'parents': ['prover']}
    api.items['grupo'] = {'id': 'grupo', 'name': 'Grupo',
                          'mimeType': 'application/vnd.google-apps.folder', 'parents': ['container']}
    api.items['grupo_saga'] = {'id': 'grupo_saga', 'name': 'Grupo SAGA',
                               'mimeType': 'application/vnd.google-apps.folder', 'parents': ['container']}

    api.items['dp_doc'] = {
        'id': 'dp_doc', 'name': '(PE) - Estrutura de Contas - Dpaschoal - Abril.2025',
        'mimeType': 'application/vnd.google-apps.document', 'parents': ['dpaschoal'], 'version': '1',
        'modifiedTime': '2025-05-13T11:33:14Z', 'webViewLink': 'https://docs.google.com/document/d/dp_doc/edit',
    }
    api.items['dp_other'] = {
        'id': 'dp_other', 'name': 'VPC Dpaschoal',
        'mimeType': 'application/vnd.google-apps.document', 'parents': ['dpaschoal'], 'version': '1',
        'modifiedTime': '2026-04-02T11:54:23Z', 'webViewLink': 'https://docs.google.com/document/d/dp_other/edit',
    }
    api.items['nex_doc'] = {
        'id': 'nex_doc', 'name': '[NEX AI] - Encerramento - Estrutura de Contas',
        'mimeType': 'application/vnd.google-apps.document', 'parents': ['nexai_ec'], 'version': '1',
        'modifiedTime': '2026-10-30T11:56:44Z', 'webViewLink': 'https://docs.google.com/document/d/nex_doc/edit',
    }
    api.items['prover_doc'] = {
        'id': 'prover_doc', 'name': '[PROVER] - Encerramento - Estrutura de Contas',
        'mimeType': 'application/vnd.google-apps.document', 'parents': ['prover_ec'], 'version': '1',
        'modifiedTime': '2026-07-17T11:20:33Z', 'webViewLink': 'https://docs.google.com/document/d/prover_doc/edit',
    }
    api.items['g_doc'] = {
        'id': 'g_doc', 'name': 'Nota Grupo',
        'mimeType': 'application/vnd.google-apps.document', 'parents': ['grupo'], 'version': '1',
        'webViewLink': 'https://docs.google.com/document/d/g_doc/edit',
    }
    api.items['gs_doc'] = {
        'id': 'gs_doc', 'name': 'Nota Saga',
        'mimeType': 'application/vnd.google-apps.document', 'parents': ['grupo_saga'], 'version': '1',
        'webViewLink': 'https://docs.google.com/document/d/gs_doc/edit',
    }

    texts = {
        'f1': 'Restauração de backup.',
        'dp_doc': 'A nova estrutura de contas da DPaschoal passou a usar conta Shared Services e conta Bankeiro.',
        'dp_other': 'Subredes da VPC DPaschoal.',
        'nex_doc': 'Nova estrutura de contas da NEX AI concluída em 2026.',
        'prover_doc': 'Nova estrutura de contas da PROVER concluída em 2026.',
        'g_doc': 'Documento genérico.',
        'gs_doc': 'Documento do Grupo SAGA.',
    }
    api.read_document = lambda fid: {'documentId': fid, 'body': {'content': [
        {'paragraph': {'elements': [{'textRun': {'content': texts[fid]}}]}}
    ]}}
    ctx = {**context(), 'root_id': 'container', 'root_ids': ['container']}
    sync_inventory(api, ctx, tmp_path)
    service = AuthorizedSearch(api, ctx, tmp_path)
    originals = {f['id']: f for f in service._current_index()['files']}

    assert _infer_client_fids(originals, 'Como ficou a nova estrutura de Contas da Dpaschoal') == {'dp_doc', 'dp_other'}
    assert _infer_client_fids(originals, 'Como ficou a estrutura de contas da NEX AI') == {'nex_doc'}
    assert _infer_client_fids(originals, 'Documentos do Grupo SAGA') == {'gs_doc'}

    semantic = SemanticContext(service, MemoryStore(), lambda: Embeddings())
    assert semantic.prepare(100)['status'] == 'complete'
    res = semantic.search('Como ficou a nova estrutura de Contas da Dpaschoal', limit=1)
    assert [item['source']['fileId'] for item in res['results']] == ['dp_doc']
    assert 'Bankeiro' in res['results'][0]['text']


def test_explicit_client_matches_inferred_selection_for_unindexed_and_title_matched_docs(tmp_path):
    from documenta_works.document_content import SHEET_MIME
    from documenta_works.semantic_context import SemanticContext

    api = FakeDrive()
    api.items['container'] = {'id': 'container', 'name': 'Clientes - Documentação Técnica',
                              'mimeType': 'application/vnd.google-apps.folder', 'parents': ['root']}
    api.items['intelbras'] = {'id': 'intelbras', 'name': 'Intelbras',
                              'mimeType': 'application/vnd.google-apps.folder', 'parents': ['container']}
    api.items['dpaschoal'] = {'id': 'dpaschoal', 'name': 'DPaschoal',
                              'mimeType': 'application/vnd.google-apps.folder', 'parents': ['container']}
    api.items['mibo'] = {
        'id': 'mibo', 'name': 'Encerramento - Projeto IA - Mibo PRD - Intelbras',
        'mimeType': 'application/vnd.google-apps.document', 'parents': ['intelbras'], 'version': '1',
        'modifiedTime': '2026-08-31T10:00:00Z', 'webViewLink': 'https://docs.google.com/document/d/mibo/edit',
    }
    api.items['estimativa_seg'] = {
        'id': 'estimativa_seg', 'name': 'Estimativa | Escopo Técnico - Intelbras - Ações Segurança',
        'mimeType': SHEET_MIME, 'parents': ['intelbras'], 'version': '1',
        'modifiedTime': '2026-07-01T10:00:00Z', 'webViewLink': 'https://docs.google.com/spreadsheets/d/estimativa_seg/edit',
    }
    api.items['intelbras_seg'] = {
        'id': 'intelbras_seg', 'name': 'Intelbras Segurança',
        'mimeType': 'application/vnd.google-apps.document', 'parents': ['intelbras'], 'version': '1',
        'modifiedTime': '2026-03-04T10:00:00Z', 'webViewLink': 'https://docs.google.com/document/d/intelbras_seg/edit',
    }
    api.items['dp_gmud'] = {
        'id': 'dp_gmud', 'name': '[Dpaschoal] GMUD - Ativação cache no API Gateway',
        'mimeType': 'application/vnd.google-apps.document', 'parents': ['dpaschoal'], 'version': '1',
        'modifiedTime': '2026-07-18T16:02:11Z', 'webViewLink': 'https://docs.google.com/document/d/dp_gmud/edit',
    }
    api.items['dp_bankeiro'] = {
        'id': 'dp_bankeiro', 'name': '(PE) - Estrutura de Contas (Bankeiro) - Dpaschoal - Abril.2025 #54522',
        'mimeType': 'application/vnd.google-apps.document', 'parents': ['dpaschoal'], 'version': '120',
        'modifiedTime': '2025-05-13T11:33:14Z', 'webViewLink': 'https://docs.google.com/document/d/dp_bankeiro/edit',
    }
    texts = {
        'f1': 'Restauração de backup.',
        'mibo': 'Restauração de backup do projeto IA Mibo PRD.',
        'intelbras_seg': ('Introdução geral do cliente. ' * 160) + 'Prazo das alterações de segurança: 30 dias úteis.',
        'dp_gmud': 'Restauração de backup do cache do API Gateway.',
        'dp_bankeiro': 'A nova estrutura de contas Bankeiro da DPaschoal possui contas Shared Services, PRD e HML.',
    }
    def real_read_doc(fid):
        return {'documentId': fid, 'body': {'content': [
            {'paragraph': {'elements': [{'textRun': {'content': texts[fid]}}]}}
        ]}}
    # Simulate unindexed intelbras_seg and dp_bankeiro during initial prepare.
    def partial_read(fid):
        if fid in {'intelbras_seg', 'dp_bankeiro'}:
            raise RuntimeError('transient')
        return real_read_doc(fid)
    api.read_document = partial_read
    api.read_spreadsheet = lambda fid: {
        'spreadsheetId': fid,
        'sheets': [{'properties': {'title': 'Escopo'}, 'data': [{'rowData': [
            {'values': [{'formattedValue': 'Alterações de segurança previstas'}]}
        ]}]}],
    }
    ctx = {**context(), 'root_id': 'container', 'root_ids': ['container']}
    sync_inventory(api, ctx, tmp_path)
    service = AuthorizedSearch(api, ctx, tmp_path)
    semantic = SemanticContext(service, MemoryStore(), lambda: Embeddings())
    assert semantic.prepare(100)['status'] == 'partial'
    api.read_document = real_read_doc

    q_intelbras = 'Quais os prazos das alterações de segurança da Intelbras?'
    inferred_ids = [x['source']['fileId'] for x in semantic.search(q_intelbras, client='', limit=2)['results']]
    explicit_ids = [x['source']['fileId'] for x in semantic.search(q_intelbras, client='Intelbras', limit=2)['results']]
    assert set(inferred_ids) == {'estimativa_seg', 'intelbras_seg'}
    assert set(explicit_ids) == {'estimativa_seg', 'intelbras_seg'}

    # "nova" in "nova estrutura" must not let a 2026 off-topic GMUD push the 2025 Bankeiro doc out of top results.
    q_dp = 'Como ficou a nova estrutura de Contas bankeiro da Dpaschoal'
    dp_inferred = [x['source']['fileId'] for x in semantic.search(q_dp, client='', limit=1)['results']]
    dp_explicit = [x['source']['fileId'] for x in semantic.search(q_dp, client='DPaschoal', limit=1)['results']]
    assert dp_inferred == ['dp_bankeiro']
    assert dp_explicit == ['dp_bankeiro']


def test_explicit_client_association_and_collision_protection(tmp_path):
    from documenta_works.semantic_context import SemanticContext

    api = FakeDrive()
    api.items['container'] = {'id': 'container', 'name': 'Clientes - Documentação Técnica',
                              'mimeType': 'application/vnd.google-apps.folder', 'parents': ['root']}
    api.items['dp_main'] = {'id': 'dp_main', 'name': 'DPaschoal',
                            'mimeType': 'application/vnd.google-apps.folder', 'parents': ['container']}
    api.items['dp_autocred'] = {'id': 'dp_autocred', 'name': 'Dpaschoal (Autocred)',
                                'mimeType': 'application/vnd.google-apps.folder', 'parents': ['container']}
    api.items['dp_sub'] = {'id': 'dp_sub', 'name': 'Documentacao bankeiro',
                           'mimeType': 'application/vnd.google-apps.folder', 'parents': ['dp_autocred']}
    api.items['intelbras'] = {'id': 'intelbras', 'name': 'Intelbras',
                              'mimeType': 'application/vnd.google-apps.folder', 'parents': ['container']}
    api.items['dms'] = {'id': 'dms', 'name': 'DMS',
                        'mimeType': 'application/vnd.google-apps.folder', 'parents': ['container']}
    api.items['openvpn'] = {'id': 'openvpn', 'name': 'OpenVPN',
                            'mimeType': 'application/vnd.google-apps.folder', 'parents': ['container']}

    api.items['doc_main'] = {
        'id': 'doc_main', 'name': 'Estrutura de Contas Bankeiro',
        'mimeType': 'application/vnd.google-apps.document', 'parents': ['dp_main'], 'version': '1',
        'webViewLink': 'https://docs.google.com/document/d/doc_main/edit',
    }
    api.items['doc_autocred'] = {
        'id': 'doc_autocred', 'name': 'Briefing Autocred Bankeiro',
        'mimeType': 'application/vnd.google-apps.document', 'parents': ['dp_sub'], 'version': '1',
        'webViewLink': 'https://docs.google.com/document/d/doc_autocred/edit',
    }
    api.items['doc_intelbras'] = {
        'id': 'doc_intelbras', 'name': 'Migração com DMS e OpenVPN',
        'mimeType': 'application/vnd.google-apps.document', 'parents': ['intelbras'], 'version': '1',
        'webViewLink': 'https://docs.google.com/document/d/doc_intelbras/edit',
    }
    api.items['doc_dms'] = {
        'id': 'doc_dms', 'name': 'Assessment DMS',
        'mimeType': 'application/vnd.google-apps.document', 'parents': ['dms'], 'version': '1',
        'webViewLink': 'https://docs.google.com/document/d/doc_dms/edit',
    }
    texts = {
        'f1': 'Restauração de backup.',
        'doc_main': 'Restauração de backup da estrutura de contas Bankeiro.',
        'doc_autocred': 'Restauração de backup do Briefing Autocred Bankeiro.',
        'doc_intelbras': 'Restauração de backup com migração DMS.',
        'doc_dms': 'Restauração de backup da empresa DMS.',
    }
    api.read_document = lambda fid: {'documentId': fid, 'body': {'content': [
        {'paragraph': {'elements': [{'textRun': {'content': texts[fid]}}]}}
    ]}}
    ctx = {**context(), 'root_id': 'container', 'root_ids': ['container']}
    sync_inventory(api, ctx, tmp_path)
    service = AuthorizedSearch(api, ctx, tmp_path)
    semantic = SemanticContext(service, MemoryStore(), lambda: Embeddings())
    assert semantic.prepare(100)['status'] == 'complete'

    # 1. Without confirmed association, DPaschoal and Dpaschoal (Autocred) are NOT automatically merged.
    (tmp_path / 'folder_associations.json').write_text(json.dumps({
        'dp_main': {'name': 'DPaschoal', 'confirmed': True},
        'dp_autocred': {'name': 'DPaschoal', 'confirmed': False, 'review': True},
    }))
    res_unconfirmed = semantic.search('Restauração de backup Bankeiro', client='DPaschoal', limit=5)
    assert [x['source']['fileId'] for x in res_unconfirmed['results']] == ['doc_main']

    # 2. With explicit confirmed association on both folder IDs, both folders belong to entity DPaschoal,
    # while preserving their distinct project paths.
    (tmp_path / 'folder_associations.json').write_text(json.dumps({
        'dp_main': {'name': 'DPaschoal', 'confirmed': True},
        'dp_autocred': {'name': 'DPaschoal', 'confirmed': True},
    }))
    res_confirmed = semantic.search('Restauração de backup Bankeiro', client='DPaschoal', limit=5)
    assert {x['source']['fileId'] for x in res_confirmed['results']} == {'doc_main', 'doc_autocred'}
    autocred_src = next(x['source'] for x in res_confirmed['results'] if x['source']['fileId'] == 'doc_autocred')
    assert autocred_src['path'] == ['Dpaschoal (Autocred)', 'Documentacao bankeiro']

    # 3. Technical terms (DMS, OpenVPN) and container root name do not trigger false client switches,
    # unless explicitly qualified as a client/company/folder.
    assert service.chat_clients('Teve migração com DMS ou túnel OpenVPN?') == []
    assert service.chat_clients('Procure na documentação técnica as alterações da Intelbras com DMS') == ['Intelbras']
    assert service.chat_clients('Quais são os documentos do cliente DMS?') == ['DMS']


def test_prepare_uses_folder_cache_and_reports_specific_failure_reasons(tmp_path):
    from documenta_works.drive import DriveError
    from documenta_works.local_embeddings import EmbeddingError

    api, texts, reads, service, store, semantic = rig(tmp_path)
    api.items['deep'] = {'id': 'deep', 'name': 'Projeto', 'mimeType': 'application/vnd.google-apps.folder', 'parents': ['client']}
    api.items['f3'] = dict(api.items['f1'], id='f3', name='Doc 3', parents=['deep'])
    api.items['f4'] = dict(api.items['f1'], id='f4', name='Doc 4', parents=['deep'])
    texts['f3'] = 'Restauração de backup 3.'
    texts['f4'] = 'Restauração de backup 4.'
    sync_inventory(api, context(), tmp_path)
    api.calls.clear()
    res = semantic.prepare(100)
    assert res['status'] == 'complete'
    # Pre-check folder cache avoids walking ancestor folders multiple times across documents;
    # post-embed recheck only does one live check per file.
    assert api.calls.count('client') <= 6

    # Verify specific DriveError and EmbeddingError codes surface in failureReasons
    # instead of collapsing into generic prepare_error.
    api.items['f5'] = dict(api.items['f1'], id='f5', name='Doc 5', parents=['deep'])
    api.items['f6'] = dict(api.items['f1'], id='f6', name='Doc 6', parents=['deep'])
    texts['f5'] = 'Texto 5'
    texts['f6'] = 'Texto 6'
    sync_inventory(api, context(), tmp_path)

    orig_read = api.read_document

    def read_or_fail(fid):
        if fid == 'f5':
            raise DriveError('rate_limited')
        return orig_read(fid)

    api.read_document = read_or_fail
    orig_embed = Embeddings.embed

    def embed_or_fail(self, batch):
        if batch and 'Texto 6' in batch[0]:
            raise EmbeddingError('tokenization_failed')
        return orig_embed(self, batch)

    semantic.model().embed = lambda batch: embed_or_fail(semantic.model(), batch)
    partial = semantic.prepare(100)
    assert partial['status'] == 'partial'
    assert partial['failureReasons'] == {'rate_limited': 1, 'tokenization_failed': 1}


def test_prepare_skips_store_rewrite_on_consecutive_failures(tmp_path):
    api, texts, reads, service, store, semantic = rig(tmp_path)
    semantic.prepare(100)
    api.items['f3'] = dict(api.items['f1'], id='f3', name='Doc 3')
    api.items['f4'] = dict(api.items['f1'], id='f4', name='Doc 4')
    api.items['f5'] = dict(api.items['f1'], id='f5', name='Doc 5')
    sync_inventory(api, context(), tmp_path)
    api.denied.update({'f3', 'f4', 'f5'})

    saves = []
    orig_save = store.save

    def counting_save(state):
        saves.append(state['cursor'])
        return orig_save(state)

    store.save = counting_save
    res = semantic.prepare(100)
    assert res['status'] == 'partial' and res['failures'] == 3
    # No per-failure encrypted store rewrite inside the loop: at most initial stamp update + final cursor save.
    assert len(saves) <= 2





def test_topic_folder_alias_is_not_a_chat_client(tmp_path):
    _, _, _, service, _, _ = rig(tmp_path)
    inventory = service._current_index()
    for item in inventory['files']:
        item['path'] = ['Clientes - Documentação Técnica', 'Grupo SAGA', 'Documentos 3C', 'Arquitetura Atual']
        item['clientFolder'] = {'id': 'container', 'name': 'Clientes - Documentação Técnica'}
    service._current_index = lambda: inventory
    service.index.names['arquitetura atual'] = {'topic'}
    service.index.folders['topic'] = 'Arquitetura Atual'
    assert service.chat_clients('Como está a arquitetura atual do ambiente Analytics do grupo saga') == ['Grupo SAGA']
