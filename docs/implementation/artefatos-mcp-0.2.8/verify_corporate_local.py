import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import zipfile

root = Path('/home/davidwp/smart-folder-local-only')
base = Path(tempfile.mkdtemp(prefix='dw corporativo teste '))
out = root / 'docs/implementation/artefatos-mcp-0.2.8'
out.mkdir(parents=True, exist_ok=True)
client = {'installed': {'client_id': 'synthetic-client-id', 'client_secret': 'SYNTHETIC_CONFIG_MARKER',
                        'auth_uri': 'https://accounts.google.com/o/oauth2/auth',
                        'token_uri': 'https://oauth2.googleapis.com/token'}}
source = base / 'Configuração fictícia.json'
source.write_text(json.dumps(client))
home = base / 'Usuário teste'
env = {'HOME': str(home), 'PATH': '/home/davidwp/.local/bin:/usr/local/bin:/usr/bin:/bin',
       'LANG': 'C.UTF-8', 'PYTHONDONTWRITEBYTECODE': '1'}
company = base / 'empresa-sintetica.zip'
packager = root / 'dist/documenta-works-installer-0.2.8/prepare_company_package.py'
prepared = subprocess.run(['/usr/bin/python3', str(packager), '--oauth-client', str(source), '--output', str(company)],
                          env=env, capture_output=True, text=True, timeout=30)
assert prepared.returncode == 0
extracted = base / 'Instalador com espaços'
with zipfile.ZipFile(company) as archive:
    checks = json.loads(archive.read('checksums.json'))
    assert all(hashlib.sha256(archive.read(n)).hexdigest() == h for n, h in checks.items())
    archive.extractall(extracted)
result = subprocess.run(['/usr/bin/python3', str(extracted / 'bootstrap_install.py'), '--no-ui'],
                        env=env, input='s\nc\n', capture_output=True, text=True, timeout=180, cwd='/tmp')
(out / 'corporate-install.log').write_text(result.stdout + result.stderr)
assert result.returncode == 130, result.returncode
target = home / '.config/documenta-works/google-oauth-client.json'
assert json.loads(target.read_text()) == client
assert 'SYNTHETIC_CONFIG_MARKER' not in result.stdout + result.stderr
receipt = json.loads((home / '.config/documenta-works/install.json').read_text())
assert receipt['version'] == '0.2.8'
assert not (home / '.config/documenta-works/config.json').exists()
evidence = {'version': '0.2.8', 'packagePreparationExit': 0, 'installExit': 130,
            'cancelledBeforeGoogleLogin': True, 'corporateConfigCopied': True,
            'configValuesNotPrinted': True, 'personalOAuthUsed': False, 'googleApiCalled': False,
            'nativeWindows': False, 'platform': 'WSL2; new isolated HOME',
            'configType': 'synthetic; not usable for Google login'}
(out / 'results.json').write_text(json.dumps(evidence, indent=2))
print(json.dumps(evidence, indent=2))
