import json
import threading
from urllib.error import HTTPError
from urllib.request import Request, ProxyHandler, build_opener

import pytest

from documenta_works.browser_setup import SetupController, make_server
from documenta_works.paths import resolve_paths
from test_chat_controller import rig, finished

urlopen = build_opener(ProxyHandler({})).open


@pytest.fixture
def chat_server(tmp_path):
    chat, calls, provider = rig(tmp_path / 'chat')
    setup = SetupController(resolve_paths(tmp_path / 'setup', 'linux'))
    server = make_server(setup, chat_controller=chat)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server, chat, calls, provider
    server.shutdown()
    server.server_close()
    thread.join(2)


def request(server, action, body=None, origin=True, token=True):
    base = f'http://127.0.0.1:{server.server_port}'
    headers = {'Content-Type': 'application/json'}
    if origin:
        headers['Origin'] = base
    if token:
        headers['X-Documenta-Session'] = server.session
    return urlopen(Request(base + '/' + server.session + '/chat/' + action,
                           data=json.dumps(body).encode() if body is not None else None,
                           headers=headers))


def test_chat_page_and_status_have_no_side_effects(chat_server):
    server, chat, calls, provider = chat_server
    page = request(server, '').read().decode()
    assert 'Documenta Works' in page and 'nonce="' + server.session + '"' in page
    response = request(server, 'status')
    assert response.headers['Cache-Control'] == 'no-store'
    assert "frame-ancestors 'none'" in response.headers['Content-Security-Policy']
    assert json.loads(response.read())['messages'] == []
    assert calls == provider.prompts == []


@pytest.mark.parametrize('origin,token', [(False, True), (True, False)])
def test_chat_send_rejects_cross_origin_and_missing_nonce(chat_server, origin, token):
    server, chat, calls, provider = chat_server
    with pytest.raises(HTTPError) as err:
        request(server, 'send', {'message': 'não executar'}, origin, token)
    assert err.value.code == 403
    assert not calls and not provider.prompts


def test_send_and_clear_use_chat_namespace(chat_server):
    server, chat, calls, provider = chat_server
    assert request(server, 'send', {'message': 'Como recuperar dados?'}).status == 202
    state = finished(chat)
    assert state['messages'][-1]['sources']
    assert request(server, 'clear', {}).status == 202
    assert json.loads(request(server, 'status').read())['messages'] == []


def test_invalid_body_never_starts_ai(chat_server):
    server, chat, calls, provider = chat_server
    for body in [[], {'message': ''}, {'message': 7}, {'message': 'x' * 901}]:
        with pytest.raises(HTTPError) as err:
            request(server, 'send', body)
        assert err.value.code in {400, 422}
    assert not calls and not provider.prompts


def test_chat_more_paginates_and_validates_message_id(tmp_path):
    from documenta_works.chat_controller import ChatController
    from documenta_works.request_audit import RequestJournal
    from test_chat_controller import Provider, result
    from types import SimpleNamespace

    paths = resolve_paths(tmp_path / 'chat', 'linux')
    provider = Provider()

    def search_context(query, offset=0):
        if offset == 0:
            res = result()
            res['pagination'] = {'offset': 0, 'limit': 5, 'nextOffset': 5, 'totalCandidates': 7}
            return res
        res = result()
        res['results'][0]['source']['fileId'] = 'f2'
        res['results'][0]['source']['name'] = 'Plano página 2'
        res['pagination'] = {'offset': 5, 'limit': 5, 'nextOffset': None, 'totalCandidates': 7}
        return res

    service = SimpleNamespace(context={'account_id': 'a', 'root_id': 'r'}, search_context=search_context)
    chat = ChatController(paths=paths, service_factory=lambda: service,
                          provider_factory=lambda: provider,
                          journal_factory=lambda: RequestJournal(paths.logs / 'requests'))
    setup = SetupController(resolve_paths(tmp_path / 'setup', 'linux'))
    server = make_server(setup, chat_controller=chat)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        assert request(server, 'send', {'message': 'Pergunta inicial'}).status == 202
        state = finished(chat)
        first_id = state['messages'][-1]['id']
        assert request(server, 'more', {'messageId': first_id}).status == 202
        state2 = finished(chat)
        assert state2['messages'][-1]['sources'][0]['name'] == 'Plano página 2'
        assert state2['messages'][-1]['pagination']['nextOffset'] is None
        with pytest.raises(HTTPError) as err:
            request(server, 'more', {'messageId': first_id})
        assert err.value.code == 422
    finally:
        server.shutdown()
        server.server_close()
        thread.join(2)
