import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

root = Path('/home/davidwp/smart-folder-local-only')
home = Path(json.loads((root / 'docs/implementation/artefatos-mcp-0.2.4/results.json').read_text())['temporaryHome'])
out = root / 'docs/implementation/artefatos-mcp-0.2.6'
out.mkdir(parents=True, exist_ok=True)
env = {'HOME': str(home), 'PATH': '/home/davidwp/.local/bin:/usr/local/bin:/usr/bin:/bin',
       'LANG': 'C.UTF-8', 'PYTHONDONTWRITEBYTECODE': '1'}
result = subprocess.run(['/usr/bin/python3', str(root / 'dist/documenta-works-installer-0.2.6/bootstrap_install.py'), '--no-ui'],
                        env=env, input='s\n', capture_output=True, text=True, timeout=180, cwd='/tmp')
(out / 'update.log').write_text(result.stdout + result.stderr)
assert result.returncode == 0, result.returncode
receipt = json.loads((home / '.config/documenta-works/install.json').read_text())
assert receipt['version'] == '0.2.6'
python = str(Path(receipt['runtime']) / 'bin/python')


async def check():
    params = StdioServerParameters(command=python,
        args=['-I', '-m', 'documenta_works.mcp_server', '--config', str(home / 'absent-config.json')], env=env)
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as session:
            await session.initialize()
            names = {t.name for t in (await session.list_tools()).tools}
            assert names == {'find_documents', 'list_clients', 'inventory_status'}
            ids = []
            for name, args in [('find_documents', {'client': 'PRIVATE_SENTINEL'}), ('list_clients', {}), ('inventory_status', {})]:
                response = await session.call_tool(name, args)
                data = json.loads(next(x.text for x in response.content if hasattr(x, 'text')))
                assert data['status'] == 'access_unverified'
                assert data['audit']['recorded']
                ids.append(data['audit']['requestId'])
            assert len(set(ids)) == 3
            return ids


ids = asyncio.run(check())
command = subprocess.run([python, '-I', '-m', 'documenta_works.cli', 'record-request', '--operation', 'update', '--outcome', 'ok'],
                         env=env, capture_output=True, text=True, check=True)
manual_id = json.loads(command.stdout)['requestId']
files = list((home / '.local/state/documenta-works/requests').rglob('*.json'))
records = [json.loads(p.read_text()) for p in files]
selected = [r for r in records if r['requestId'] in ids + [manual_id]]
assert len(selected) == 4
assert all(r['state'] == 'completed' for r in selected)
assert sum(r['source'] == 'mcp' for r in selected) == 3
assert 'PRIVATE_SENTINEL' not in json.dumps(selected)
(out / 'synthetic-records.json').write_text(json.dumps(selected, indent=2))
evidence = {'installedVersion': '0.2.6', 'updateExit': 0, 'mcpTools': 3, 'recordsWritten': 4,
            'mcpRecords': 3, 'selfReportedRecords': 1, 'queryArgumentsNotLogged': True,
            'googleOAuth': False, 'modelSession': False, 'platform': 'WSL2; no native Windows'}
(out / 'results.json').write_text(json.dumps(evidence, indent=2))
print(json.dumps(evidence, indent=2))
