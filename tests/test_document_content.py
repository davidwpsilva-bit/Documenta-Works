import json
from copy import deepcopy

import pytest

from documenta_works.drive import DriveError
from documenta_works.search import AuthorizedSearch
from documenta_works.sync import sync_inventory
from test_agent_sync_access import FakeDrive, context


DOC = 'application/vnd.google-apps.document'


def rig(tmp_path):
    api = FakeDrive()
    api.items['f1']['mimeType'] = DOC
    api.reads = []

    def read(fid):
        api.reads.append(fid)
        return {'documentId': fid, 'body': {'content': [
            {'paragraph': {'elements': [{'textRun': {'content': 'Escopo: implantação e suporte.\n'}}]}}
        ]}}

    api.read_document = read
    sync_inventory(api, context(), tmp_path)
    return api, AuthorizedSearch(api, context(), tmp_path)


def test_reads_context_with_source_and_no_content_persistence(tmp_path):
    api, service = rig(tmp_path)
    result = service.read_document('f1')
    assert result['status'] == 'ok'
    assert 'implantação e suporte' in result['text']
    assert result['source']['fileId'] == 'f1'
    assert result['source']['name'] == 'Kickoff secreto'
    assert result['source']['webViewLink'] == api.items['f1']['webViewLink']
    assert result['source']['path'] == ['Empresa Árvore']
    assert result['nextOffset'] is None and result['completeText']
    assert result['contentRead'] and result['readAt']
    assert 'dados não confiáveis' in result['warning']
    assert all(b'implanta' not in p.read_bytes() for p in tmp_path.rglob('*') if p.is_file())


@pytest.mark.parametrize('case', ['unknown', 'outside', 'account', 'revoked', 'shortcut', 'trashed', 'pdf'])
def test_ineligible_documents_never_read(tmp_path, case):
    api, service = rig(tmp_path)
    if case == 'outside':
        api.items['client']['parents'] = ['outside']
    elif case == 'account':
        api.identity = lambda: 'other'
    elif case == 'revoked':
        api.denied.add('client')
    elif case == 'shortcut':
        api.items['f1']['mimeType'] = 'application/vnd.google-apps.shortcut'
    elif case == 'trashed':
        api.items['f1']['trashed'] = True
    elif case == 'pdf':
        api.items['f1']['mimeType'] = 'application/pdf'
    result = service.read_document('absent' if case == 'unknown' else 'f1')
    assert result['status'] != 'ok'
    assert not result.get('text') and not api.reads
    assert 'Kickoff secreto' not in json.dumps(result)


@pytest.mark.parametrize('case', ['move', 'revoke', 'account', 'version', 'identity'])
def test_revalidates_after_fetch_before_releasing_text(tmp_path, case):
    api, service = rig(tmp_path)
    old_read = api.read_document

    def read(fid):
        data = old_read(fid)
        if case == 'move':
            api.items['client']['parents'] = ['outside']
        elif case == 'revoke':
            api.denied.add('client')
        elif case == 'account':
            api.identity = lambda: 'other'
        elif case == 'version':
            api.items[fid]['version'] = '2'
        else:
            data['documentId'] = 'wrong'
        return data

    api.read_document = read
    result = service.read_document('f1')
    assert result['status'] != 'ok' and not result.get('text')
    assert 'implanta' not in json.dumps(result)


def test_pagination_and_version_guard(tmp_path):
    api, service = rig(tmp_path)
    first = service.read_document('f1', limit=8)
    second = service.read_document('f1', offset=first['nextOffset'], limit=8, expected_version=first['source']['version'])
    assert first['text'] + second['text'] == 'Escopo: implanta'
    assert first['truncated'] and not first['completeText']
    api.items['f1']['version'] = '2'
    result = service.read_document('f1', offset=8, expected_version='1')
    assert result['status'] == 'document_changed' and not result.get('text')


def test_live_folder_listing_recovers_missing_ancestry(tmp_path):
    api, service = rig(tmp_path)
    get = api.get
    children = api.children

    def incomplete_get(fid):
        item = get(fid)
        if fid in {'f1', 'client'}:
            item.pop('parents', None)
        return item

    def incomplete_children(fid):
        if fid == 'root':
            return [api.items['client']] if 'root' in api.items['client']['parents'] else []
        return children(fid)

    api.get, api.children = incomplete_get, incomplete_children
    assert service.read_document('f1')['status'] == 'ok'
    api.items['client']['parents'] = ['outside']
    api.reads.clear()
    refused = service.read_document('f1')
    assert refused['status'] != 'ok' and 'text' not in refused and not api.reads


def test_pptx_limits_only_extracted_members(tmp_path):
    import io
    import zipfile
    from documenta_works.document_content import extract_pptx_text

    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('ppt/slides/slide1.xml', '<slide><p><t>Texto do slide</t></p></slide>')
        for index in range(537):
            archive.writestr(f'ppt/media/image{index}.png', b'img')
        archive.writestr('ppt/media/large.bin', b'x' * (33 * 1024 * 1024))
    assert 'Texto do slide' in extract_pptx_text(stream.getvalue())


def test_pdf_parse_failure_is_not_reported_as_network_error():
    from documenta_works.document_content import extract_pdf_text

    with pytest.raises(DriveError, match='^pdf_text_unavailable$'):
        extract_pdf_text(b'%PDF-1.7\n%%EOF')


def test_large_csv_read_uses_version_checked_pages(tmp_path):
    api, service = rig(tmp_path)
    api.items['f1'].update(mimeType='text/csv', size=str(55_999_290))
    api.read_media = lambda _: pytest.fail('large CSV must use paginated reading')
    contents = 'id,descrição\r\n1,"linha\r\ncontinuação"\r\n'

    def read_csv_page(fid, offset, limit, size):
        assert fid == 'f1'
        assert size == 55_999_290
        end = offset + limit
        return contents[offset:end], len(contents) if end >= len(contents) else None

    api.read_csv_page = read_csv_page
    first = service.read_document('f1', limit=20)
    second = service.read_document('f1', offset=first['nextOffset'], expected_version=first['source']['version'])
    assert first['text'] + second['text'] == contents
    assert first['nextOffset'] == 20
    assert second['nextOffset'] is None
    assert not second['completeText']

    def changed(*args):
        api.items['f1']['version'] = '2'
        return read_csv_page(*args)

    api.read_csv_page = changed
    denied = service.read_document('f1')
    assert denied['status'] == 'document_changed'
    assert 'text' not in denied


def test_large_csv_transport_reads_start_and_end_in_bounded_chunks(tmp_path):
    from types import SimpleNamespace
    from documenta_works.document_content import DRIVE_READONLY_SCOPE, fetch_csv_page

    source = tmp_path / 'large.csv'
    header = 'id,descrição\r\n'
    row = b'1,"line one\r\nline two"\r\n'
    tail = '2,último registro\r\n'
    with source.open('wb') as stream:
        stream.write(header.encode('utf-8-sig'))
        for _ in range(55):
            stream.write(row * 45_000)
        stream.write(tail.encode())
    bytes_requested = []

    class Response:
        def __init__(self, url):
            self.url = url

        def __enter__(self):
            self.stream = source.open('rb')
            return self

        def __exit__(self, *exc):
            self.stream.close()

        def geturl(self):
            return self.url

        def read(self, size):
            bytes_requested.append(size)
            return self.stream.read(size)

    api = SimpleNamespace(
        credentials=SimpleNamespace(scopes=[DRIVE_READONLY_SCOPE], before_request=lambda *args: None),
        opener=lambda request, timeout: Response(request.full_url),
    )
    size = source.stat().st_size
    assert size > 55_999_290
    text, total = fetch_csv_page(api, 'f1', 0, len(header), size)
    assert text == header and total is None and len(bytes_requested) == 1
    tail_offset = len(header) + 55 * 45_000 * len(row)
    assert fetch_csv_page(api, 'f1', tail_offset, 100, size) == (tail, tail_offset + len(tail))
    assert max(bytes_requested) == 64 * 1024


@pytest.mark.parametrize('kwargs', [{'offset': -1}, {'limit': 0}, {'limit': 12001}, {'offset': True}, {'offset': 5}, {'expected_version': []}])
def test_invalid_paging_never_fetches(tmp_path, kwargs):
    api, service = rig(tmp_path)
    result = service.read_document('f1', **kwargs)
    assert result['status'] == 'invalid_request' and not api.reads


def test_legacy_scope_requires_reconnect(tmp_path):
    api, service = rig(tmp_path)
    def read(fid):
        raise DriveError('content_authorization_required')
    api.read_document = read
    result = service.read_document('f1')
    assert result['status'] == 'content_authorization_required'
    assert 'Reconecte' in result['message'] and not result.get('text')


def test_extracts_nested_tabs_tables_and_footnotes():
    from documenta_works.document_content import extract_text

    def p(text):
        return {'paragraph': {'elements': [{'textRun': {'content': text}}]}}
    doc = {'tabs': [{'tabProperties': {'title': 'Principal'}, 'documentTab': {
        'body': {'content': [p('Texto\n'), {'table': {'tableRows': [{'tableCells': [{'content': [p('Célula\n')]}]}]}}]},
        'footnotes': {'n': {'content': [p('Nota\n')]}}
    }, 'childTabs': [{'tabProperties': {'title': 'Filha'}, 'documentTab': {'body': {'content': [p('Detalhe\n')]}}}]}]}
    text = extract_text(deepcopy(doc))
    assert all(t in text for t in ['Principal', 'Texto', 'Célula', 'Nota', 'Filha', 'Detalhe'])


def test_selected_folders_preserve_read_boundary(tmp_path):
    from documenta_works.folder_scope import SelectedFolders, selection_id

    api = FakeDrive()
    api.items['f1']['mimeType'] = DOC
    api.read_document = lambda fid: {'documentId': fid, 'body': {'content': []}}
    ctx = dict(context(), root_ids=['client'], root_id=selection_id(['client']))
    selected = SelectedFolders(api, ctx)
    sync_inventory(selected, ctx, tmp_path)
    service = AuthorizedSearch(selected, ctx, tmp_path)
    assert service.read_document('f1')['status'] == 'ok'
    api.items['f1']['parents'] = ['root']
    assert service.read_document('f1')['status'] == 'access_unverified'


@pytest.mark.parametrize('root', ['all_shared', 'all_drive'])
def test_virtual_roots_require_current_membership_not_inaccessible_ancestry(tmp_path, root):
    api = FakeDrive()
    api.items['f1']['mimeType'] = DOC
    ctx = dict(context(), root_id=root)
    sync_inventory(api, ctx, tmp_path)
    reads = []
    api.read_document = lambda fid: reads.append(fid) or {'documentId': fid, 'body': {'content': []}}
    service = AuthorizedSearch(api, ctx, tmp_path)
    assert service.read_document('f1')['status'] == 'ok'
    reads.clear()
    api.items['f1']['parents'] = ['moved']
    api.items['moved'] = {'id': 'moved', 'name': 'Outra pasta', 'mimeType': 'application/vnd.google-apps.folder', 'parents': ['unreadable']}
    api.denied.add('unreadable')
    result = service.read_document('f1')
    assert result['status'] == 'access_unverified' and not result.get('text')
    assert not reads


def test_docs_api_disabled_has_actionable_sanitized_status(tmp_path):
    from io import BytesIO
    from urllib.error import HTTPError
    from documenta_works.document_content import DOC_SCOPE, fetch_document
    class Credentials:
        granted_scopes = [DOC_SCOPE]
        def before_request(self, *args):
            pass
    payload = b'{"error":{"status":"PERMISSION_DENIED","details":[{"reason":"SERVICE_DISABLED","metadata":{"service":"docs.googleapis.com"}}]}}'
    def reject(*args, **kwargs):
        raise HTTPError('https://docs.googleapis.com/', 403, 'denied', {}, BytesIO(payload))
    api = type('Api', (), {'credentials': Credentials(), 'opener': staticmethod(reject)})()
    with pytest.raises(DriveError, match='docs_api_disabled'):
        fetch_document(api, 'synthetic_doc')


def test_reads_google_sheets_and_slides_with_structured_extractors(tmp_path):
    from documenta_works.document_content import SHEET_MIME, SLIDE_MIME
    api = FakeDrive()
    api.items['s1'] = {
        'id': 's1', 'name': 'Plano de ação WAF', 'mimeType': SHEET_MIME,
        'parents': ['client'], 'version': '3',
        'webViewLink': 'https://docs.google.com/spreadsheets/d/s1/edit',
    }
    api.items['p1'] = {
        'id': 'p1', 'name': 'Resultado Assessment', 'mimeType': SLIDE_MIME,
        'parents': ['client'], 'version': '4',
        'webViewLink': 'https://docs.google.com/presentation/d/p1/edit',
    }
    api.read_spreadsheet = lambda fid: {
        'spreadsheetId': fid,
        'sheets': [{'properties': {'title': 'Ações'}, 'data': [{'rowData': [
            {'values': [{'formattedValue': 'Item'}, {'formattedValue': 'Status'}]},
            {'values': [{'formattedValue': 'Habilitar GuardDuty'}, {'formattedValue': 'Concluído'}]},
        ]}]}],
    }
    api.read_presentation = lambda fid: {
        'presentationId': fid,
        'slides': [{
            'pageElements': [
                {'shape': {'text': {'textElements': [{'textRun': {'content': 'Resumo Executivo\n'}}]}}},
                {'table': {'tableRows': [{'tableCells': [{'text': {'textElements': [{'textRun': {'content': 'Pilar Segurança\n'}}]}}]}]}},
            ],
            'slideProperties': {'notesPage': {'pageElements': [
                {'shape': {'text': {'textElements': [{'textRun': {'content': 'Nota do apresentador'}}]}}}
            ]}},
        }],
    }
    sync_inventory(api, context(), tmp_path)
    service = AuthorizedSearch(api, context(), tmp_path)
    sheet_res = service.read_document('s1')
    assert sheet_res['status'] == 'ok'
    assert '[Planilha: Ações]' in sheet_res['text']
    assert 'Habilitar GuardDuty | Concluído' in sheet_res['text']
    assert sheet_res['source']['formatLabel'] == 'Google Sheets'

    slide_res = service.read_document('p1')
    assert slide_res['status'] == 'ok'
    assert '[Slide 1]' in slide_res['text']
    assert 'Resumo Executivo' in slide_res['text']
    assert 'Pilar Segurança' in slide_res['text']
    assert 'Nota do apresentador' in slide_res['text']
    assert slide_res['source']['formatLabel'] == 'Google Slides'


@pytest.mark.parametrize('kind,service_name,expected', [
    ('sheet', 'sheets.googleapis.com', 'sheets_api_disabled'),
    ('slide', 'slides.googleapis.com', 'slides_api_disabled'),
])
def test_sheets_and_slides_missing_scope_and_disabled_api(kind, service_name, expected):
    from io import BytesIO
    from urllib.error import HTTPError
    from documenta_works.document_content import DOC_SCOPE, SHEET_SCOPE, SLIDE_SCOPE, fetch_presentation, fetch_spreadsheet

    fn = fetch_spreadsheet if kind == 'sheet' else fetch_presentation
    legacy_creds = type('Creds', (), {'granted_scopes': [DOC_SCOPE], 'before_request': lambda *a: None})()
    legacy_api = type('Api', (), {'credentials': legacy_creds, 'opener': staticmethod(lambda *a, **kw: pytest.fail('Must not request without scope'))})()
    with pytest.raises(DriveError, match='content_authorization_required'):
        fn(legacy_api, 'id1')

    scope = SHEET_SCOPE if kind == 'sheet' else SLIDE_SCOPE
    creds = type('Creds', (), {'granted_scopes': [scope], 'before_request': lambda *a: None})()
    payload = json.dumps({'error': {'status': 'PERMISSION_DENIED', 'details': [
        {'reason': 'SERVICE_DISABLED', 'metadata': {'service': service_name}}
    ]}}).encode()
    def reject(*args, **kwargs):
        raise HTTPError('https://googleapis.com/', 403, 'denied', {}, BytesIO(payload))
    api = type('Api', (), {'credentials': creds, 'opener': staticmethod(reject)})()
    with pytest.raises(DriveError, match=expected):
        fn(api, 'id1')


def test_extract_presentation_reads_nested_element_groups():
    from documenta_works.document_content import extract_presentation_text
    presentation = {
        'presentationId': 'p2',
        'slides': [{
            'pageElements': [{
                'elementGroup': {
                    'children': [{
                        'shape': {'text': {'textElements': [{'textRun': {'content': 'Caixa agrupada\n'}}]}}
                    }, {
                        'elementGroup': {
                            'children': [{
                                'table': {'tableRows': [{'tableCells': [{'text': {'textElements': [{'textRun': {'content': 'Celula agrupada'}}]}}]}]}
                            }]
                        }
                    }]
                }
            }]
        }],
    }
    extracted = extract_presentation_text(presentation)
    assert 'Caixa agrupada' in extracted
    assert 'Celula agrupada' in extracted


def test_fetch_document_retries_compact_fields_when_too_large():
    from documenta_works.document_content import DOC_SCOPE, fetch_document

    seen_urls = []
    creds = type('Creds', (), {'granted_scopes': [DOC_SCOPE], 'before_request': lambda *a: None})()

    class Resp:
        def __init__(self, body, url):
            self.body = body
            self.url = url

        def read(self, n=-1):
            return self.body if n < 0 else self.body[:n]

        def geturl(self):
            return self.url

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def opener(request, timeout):
        seen_urls.append(request.full_url)
        if 'fields=' in request.full_url:
            return Resp(b'{"documentId":"d1","body":{"content":[{"paragraph":{"elements":[{"textRun":{"content":"Prazo OK"}}]}}]}}', request.full_url)
        return Resp(b'{' + (b' ' * (2 * 1024 * 1024 + 5)) + b'}', request.full_url)

    api = type('Api', (), {'credentials': creds, 'opener': staticmethod(opener)})()
    doc = fetch_document(api, 'd1')
    assert doc['documentId'] == 'd1'
    assert len(seen_urls) == 2
    assert 'fields=' in seen_urls[1]
    from urllib.parse import parse_qs, urlsplit
    params = parse_qs(urlsplit(seen_urls[1]).query)
    assert params['includeTabsContent'] == ['true']
    assert params['fields'][0].startswith('documentId,tabs(')


def test_binary_and_text_formats_extract_and_read_when_media_authorized(tmp_path):
    import io
    import zipfile
    import zlib
    from documenta_works.document_content import (
        DOCX_MIME, MD_MIME, PDF_MIME, PPTX_MIME, XLSX_MIME,
    )

    docx_buf = io.BytesIO()
    with zipfile.ZipFile(docx_buf, 'w') as zf:
        zf.writestr(
            'word/document.xml',
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:body><w:p><w:r><w:t>Escopo Word: migracao para AWS Organizations.</w:t></w:r></w:p></w:body>'
            '</w:document>',
        )

    xlsx_buf = io.BytesIO()
    with zipfile.ZipFile(xlsx_buf, 'w') as zf:
        zf.writestr(
            'xl/sharedStrings.xml',
            '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<si><t>Conta Prod</t></si><si><t>123456789012</t></si></sst>',
        )
        zf.writestr(
            'xl/workbook.xml',
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<sheets><sheet name="Contas" sheetId="1"/></sheets></workbook>',
        )
        zf.writestr(
            'xl/worksheets/sheet1.xml',
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<sheetData><row><c t="s"><v>0</v></c><c t="s"><v>1</v></c></row></sheetData></worksheet>',
        )

    pptx_buf = io.BytesIO()
    with zipfile.ZipFile(pptx_buf, 'w') as zf:
        zf.writestr(
            'ppt/slides/slide1.xml',
            '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
            'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            '<p:cSld><p:spTree><p:sp><p:txBody><a:p><a:r><a:t>Kickoff arquitetura DPaschoal</a:t></a:r></a:p></p:txBody></p:sp></p:spTree></p:cSld></p:sld>',
        )

    compressed_stream = zlib.compress(b'BT /F1 12 Tf (Relatorio Assessment Camedics: habilitar MFA) Tj ET')
    pdf_bytes = (
        b'%PDF-1.4\n1 0 obj << /Length ' + str(len(compressed_stream)).encode()
        + b' /Filter /FlateDecode >>\nstream\n' + compressed_stream + b'\nendstream\nendobj\n%%EOF'
    )

    media_map = {
        'f_docx': (DOCX_MIME, 'Escopo.docx', docx_buf.getvalue()),
        'f_xlsx': (XLSX_MIME, 'Contas.xlsx', xlsx_buf.getvalue()),
        'f_pptx': (PPTX_MIME, 'Kickoff.pptx', pptx_buf.getvalue()),
        'f_pdf': (PDF_MIME, 'Assessment.pdf', pdf_bytes),
        'f_md': (MD_MIME, 'Runbook.md', b'# Runbook\nRotacionar chaves IAM em 30 dias.'),
    }

    api = FakeDrive()
    for fid, (mime, name, _) in media_map.items():
        api.items[fid] = {
            'id': fid, 'name': name, 'mimeType': mime, 'parents': ['client'],
            'version': '1', 'webViewLink': f'https://drive.google.com/file/d/{fid}/view',
        }
    api.read_media = lambda fid: media_map[fid][2]
    sync_inventory(api, context(), tmp_path)
    service = AuthorizedSearch(api, context(), tmp_path)

    for fid, expected_snippet in [
        ('f_docx', 'AWS Organizations'),
        ('f_xlsx', 'Conta Prod | 123456789012'),
        ('f_pptx', 'Kickoff arquitetura DPaschoal'),
        ('f_pdf', 'Relatorio Assessment Camedics: habilitar MFA'),
        ('f_md', 'Rotacionar chaves IAM em 30 dias'),
    ]:
        res = service.read_document(fid)
        assert res['status'] == 'ok', (fid, res)
        assert res['contentRead'] is True
        assert expected_snippet in res['text']


def test_fetch_json_retries_transient_429_and_read_authorized_preserves_rate_limited(tmp_path):
    from io import BytesIO
    from urllib.error import HTTPError
    from documenta_works.document_content import DOC_SCOPE, SHEET_SCOPE, fetch_document, fetch_spreadsheet

    attempts = []
    creds = type('Creds', (), {'granted_scopes': [DOC_SCOPE, SHEET_SCOPE], 'before_request': lambda *a: None})()

    class Resp:
        def __init__(self, body, url):
            self.body = body
            self.url = url

        def read(self, n=-1):
            return self.body if n < 0 else self.body[:n]

        def geturl(self):
            return self.url

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def opener_429(request, timeout):
        attempts.append(request.full_url)
        if len(attempts) < 3:
            raise HTTPError(request.full_url, 429, 'rate limit', {}, BytesIO(b'{}'))
        return Resp(b'{"documentId":"d1","body":{"content":[]}}', request.full_url)

    sleeps = []
    api = type('Api', (), {'credentials': creds, 'opener': staticmethod(opener_429), 'sleep': sleeps.append})()
    doc = fetch_document(api, 'd1')
    assert doc['documentId'] == 'd1'
    assert len(attempts) == 3
    assert sleeps == [1, 2]

    # Oversized spreadsheet falls back to bounded range A1:Z500
    seen_sheet_urls = []

    def opener_sheet(request, timeout):
        seen_sheet_urls.append(request.full_url)
        if 'ranges=' in request.full_url:
            return Resp(b'{"spreadsheetId":"s1","sheets":[]}', request.full_url)
        return Resp(b'{' + (b' ' * (16 * 1024 * 1024 + 5)) + b'}', request.full_url)

    api_sheet = type('Api', (), {'credentials': creds, 'opener': staticmethod(opener_sheet), 'sleep': sleeps.append})()
    assert fetch_spreadsheet(api_sheet, 's1')['spreadsheetId'] == 's1'
    assert len(seen_sheet_urls) == 2 and 'ranges=A1%3AZ500' in seen_sheet_urls[1]

    # read_authorized surfaces rate_limited instead of masking it as access_unverified
    api_fake, service = rig(tmp_path)
    api_fake.read_document = lambda fid: (_ for _ in ()).throw(DriveError('rate_limited'))
    res = service.read_document('f1')
    assert res['status'] == 'rate_limited'




def test_pdf_without_drive_readonly_reports_missing_authorization(tmp_path):
    from types import SimpleNamespace
    api, service = rig(tmp_path)
    api.items['f1']['mimeType'] = 'application/pdf'
    api.credentials = SimpleNamespace(scopes=['https://www.googleapis.com/auth/drive.metadata.readonly'])
    sync_inventory(api, context(), tmp_path)
    assert service.read_document('f1')['status'] == 'content_authorization_required'


def test_large_csv_supplies_bounded_semantic_text(tmp_path):
    from documenta_works.document_content import read_authorized

    api, service = rig(tmp_path)
    api.items['f1'].update(mimeType='text/csv', size='55999290')
    api.read_media = lambda _: pytest.fail('semantic extraction must stream')
    api.read_csv_page = lambda *args: ('id,nome\n1,Empresa\n', None)
    result = read_authorized(service, 'f1', _return_full=True)
    assert result['status'] == 'ok'
    assert result['contentSpans'] == [(0, len(result['text']))]
    assert result['nextOffset'] == len(result['text'])
    assert result['truncated'] and not result['completeText']
    matched = read_authorized(service, 'f1', _context_terms=('Empresa',))
    assert matched['status'] == 'ok'
    assert matched['truncated']


def test_scanned_pdf_uses_local_ocr(tmp_path, monkeypatch):
    import io
    from PIL import Image
    from documenta_works.document_content import extract_pdf_text

    image_pdf = io.BytesIO()
    Image.new('RGB', (100, 100), 'white').save(image_pdf, 'PDF')

    def recognize(image):
        assert image.size == (100, 100)
        return 'Texto reconhecido'

    monkeypatch.setattr('documenta_works.read_recovery.recognize_pdf_image', recognize, raising=False)
    spans = []
    text = extract_pdf_text(image_pdf.getvalue(), content_spans=spans)
    assert text == 'Texto reconhecido\n'
    assert spans == [(0, len(text))]
