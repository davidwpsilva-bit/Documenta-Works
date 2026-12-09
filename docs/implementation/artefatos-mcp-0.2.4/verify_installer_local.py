"""Isolated installation evidence; no OAuth, Drive, or model calls."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path('/home/davidwp/smart-folder-local-only')
OUT = ROOT / 'docs/implementation/artefatos-mcp-0.2.4'
OUT.mkdir(parents=True, exist_ok=True)
BASE = Path(tempfile.mkdtemp(prefix='dw validação 024 '))
HOME = BASE / 'Usuário com espaços'
CONFIG = HOME / '.config/documenta-works'
PATH = '/home/davidwp/.local/bin:/usr/local/bin:/usr/bin:/bin'
ENV = {'HOME': str(HOME), 'PATH': PATH, 'LANG': 'C.UTF-8', 'PYTHONUNBUFFERED': '1'}
RESULTS = {'platform': 'WSL2/Linux; native Windows not tested', 'temporaryHome': str(HOME), 'oauth': False, 'modelSession': False, 'cases': {}}


def invoke(name, script, expected, env=None, input_text='s\n'):
    result = subprocess.run([sys.executable, str(script)], env=env or ENV, input=input_text,
                            text=True, capture_output=True, cwd=BASE, timeout=180)
    (OUT / (name + '.log')).write_text(result.stdout + '\n' + result.stderr, encoding='utf-8')
    RESULTS['cases'][name] = {'exit': result.returncode, 'expected': expected}
    print(name, result.returncode, flush=True)
    assert result.returncode == expected, name
    return result


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


old = ROOT / 'dist/documenta-works-installer-0.2.3/bootstrap_install.py'
new = ROOT / 'dist/documenta-works-installer-0.2.4/bootstrap_install.py'
invoke('01-baseline-real-023', old, 130, input_text='s\nc\n')
context = CONFIG / 'config.json'
context.write_text(json.dumps({'schemaVersion': 1, 'account_id': 'synthetic-account',
                              'root_id': 'synthetic-root', 'credential_ref': 'synthetic-reference',
                              'assistant': 'kiro'}))
inventory = HOME / '.local/share/documenta-works/synthetic-inventory.json'
inventory.write_text('{"files": [], "synthetic": true}')
before = {str(p): digest(p) for p in (context, inventory)}
old_receipt = json.loads((CONFIG / 'install.json').read_text())
old_runtime = Path(old_receipt['runtime'])
invoke('02-real-update-024', new, 0)
receipt = json.loads((CONFIG / 'install.json').read_text())
assert receipt['version'] == '0.2.4'
assert receipt['previous_runtime'] == str(old_runtime) and old_runtime.exists()
assert before == {str(p): digest(Path(p)) for p in before}
launcher = HOME / '.local/bin/documenta-works'
unchanged = {str(p): digest(p) for p in (CONFIG / 'install.json', launcher, context, inventory)}
same = invoke('03-real-same-version', new, 0)
assert 'Successfully installed' not in same.stdout
assert unchanged == {str(p): digest(Path(p)) for p in unchanged}

pending_env = dict(ENV, PATH='/usr/bin:/bin')
pending = invoke('04-real-incompatible-kiro', new, 2, env=pending_env)
assert 'Componentes prontos; integração pendente' in pending.stdout
assert unchanged == {str(p): digest(Path(p)) for p in unchanged}

# A synthetic prior receipt forces preparation while a real pip request fails.
failure_home = BASE / 'Usuário falha'
failure_config = failure_home / '.config/documenta-works'
failure_config.mkdir(parents=True)
runtimes = failure_home / '.local/share/documenta-works/runtimes'
previous = runtimes / '0.2.3-synthetic'
previous.mkdir(parents=True)
(previous / '.documenta-owned').write_text('documenta-works:0.2.3')
old_launcher = failure_home / '.local/bin/documenta-works'
old_launcher.parent.mkdir(parents=True)
old_launcher.write_text('synthetic old launcher')
prior_file = failure_config / 'install.json'
prior_file.write_text(json.dumps({'owner': 'documenta-works', 'version': '0.2.3',
                                 'runtime': str(previous), 'launcher_sha256': digest(old_launcher)}))
prior_hash = digest(prior_file)
failed_env = dict(ENV, HOME=str(failure_home), https_proxy='http://127.0.0.1:9',
                  http_proxy='http://127.0.0.1:9', no_proxy='')
invoke('05-real-pip-failure-cleanup', new, 1, env=failed_env)
assert set(runtimes.iterdir()) == {previous}
assert digest(prior_file) == prior_hash
assert old_launcher.read_text() == 'synthetic old launcher'
RESULTS['cases']['05-real-pip-failure-cleanup']['priorInstallation'] = 'synthetic; pip failure real'
RESULTS['cases']['05-real-pip-failure-cleanup']['orphanRuntimes'] = 0

python = Path(receipt['runtime']) / 'bin/python'
probe = subprocess.run([str(python), '-I', '-c', 'import json; from documenta_works.doctor import probe_mcp; print(json.dumps(probe_mcp()))'],
                       env=ENV, capture_output=True, text=True, timeout=30, cwd=BASE)
(OUT / '06-mcp-stdio.log').write_text(probe.stdout + probe.stderr)
assert probe.returncode == 0 and json.loads(probe.stdout)['ok']
RESULTS['cases']['06-mcp-stdio'] = {'exit': 0, 'ok': True, 'modelSession': False}
(OUT / 'results.json').write_text(json.dumps(RESULTS, ensure_ascii=False, indent=2))
print(json.dumps(RESULTS, ensure_ascii=False, indent=2), flush=True)
