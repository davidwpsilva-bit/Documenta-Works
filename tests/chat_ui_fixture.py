"""Synthetic-only browser fixture: no Google, CLI authentication or paid AI calls."""
import asyncio
import tempfile
from pathlib import Path
from types import SimpleNamespace

from documenta_works.browser_setup import SetupController, make_server
from documenta_works.chat_controller import ChatController
from documenta_works.paths import resolve_paths


def _result(file_id, name, label='Google Docs', kind='document', read=True):
    return {'status': 'ok', 'contentRead': True, 'liveDriveAccessChecked': True,
            'text': 'Procedimento sintético: restaurar backup e conferir integridade.',
            'source': {'fileId': file_id, 'name': name,
                       'path': ['Documentação técnica', 'Operação e continuidade'],
                       'webViewLink': f'https://docs.google.com/{kind}/d/{file_id}/edit', 'version': '7',
                       'formatLabel': label},
            'readAt': '2026-11-13T12:00:00+00:00'}


def search(query, offset=0, limit=10):
    if 'sem índice' in query.lower():
        return {'status': 'semantic_index_not_ready', 'results': []}
    if offset > 0:
        results = [_result('synthetic-doc-3', 'Plano de continuidade')]
        pagination = {'offset': offset, 'limit': limit, 'nextOffset': None, 'totalCandidates': 3}
    else:
        results = [_result('synthetic-doc', 'Procedimento de recuperação de dados'),
                   _result('synthetic-doc-2', 'Checklist de integridade')]
        pagination = {'offset': 0, 'limit': 4, 'nextOffset': 4, 'totalCandidates': 3}
    return {'status': 'partial', 'coverage': {'complete': False}, 'results': results, 'pagination': pagination}


class Provider:
    def readiness(self):
        return {'id': 'kiro', 'label': 'Kiro', 'available': True, 'version': '2.20.1',
                'message': 'Kiro instalado; login será conferido no envio.'}

    async def reply(self, prompt, on_chunk, cancel_event):
        parts = ['### Como recuperar os dados\n\n', 'Siga o **procedimento de recuperação** descrito na fonte [1]:\n\n',
                 '- Restaure o *backup* mais recente\n- Confira a integridade com `verificar_backup.sh`\n- Libere o acesso só depois\n\n',
                 '1. Abra o painel\n2. Escolha o backup\n3. Confirme [2]\n\n',
                 '| Etapa | Prazo |\n|---|---|\n| Restaurar | Não informado |\n| Conferir | Não informado |\n\n',
                 '> A fonte não informa um prazo de execução.\n\n---\n\nSe `**` ficar aberto, ele aparece como texto.']
        for part in parts:
            await asyncio.sleep(.3)
            if cancel_event.is_set():
                return ''
            on_chunk(part)
        return ''.join(parts)


with tempfile.TemporaryDirectory(prefix='documenta-chat-ui-') as directory:
    paths = resolve_paths(Path(directory), 'linux')
    chat = ChatController(paths=paths,
        service_factory=lambda: SimpleNamespace(context={'account_id': 'synthetic', 'root_id': 'root'}, search_context=search),
        provider_factory=Provider)
    server = make_server(SetupController(paths), chat_controller=chat)
    print(f'http://127.0.0.1:{server.server_port}/{server.session}/chat/', flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
