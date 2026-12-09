from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import subprocess
from uuid import uuid4

root = Path('/home/davidwp/smart-folder-local-only')
home = Path(json.loads((root / 'docs/implementation/artefatos-mcp-0.2.4/results.json').read_text())['temporaryHome'])
out = root / 'docs/implementation/artefatos-mcp-0.2.7'
out.mkdir(parents=True, exist_ok=True)
journal = home / '.local/state/documenta-works/requests'
sample = json.loads((root / 'docs/implementation/artefatos-mcp-0.2.6/synthetic-records.json').read_text())[0]
now = datetime.now(timezone.utc)


def seed(days, state='completed'):
    when = now - timedelta(days=days)
    value = dict(sample, requestId=str(uuid4()), state=state,
                 startedAt=(when - timedelta(seconds=1)).isoformat(), finishedAt=when.isoformat())
    if state == 'started':
        for field in ('finishedAt', 'durationMs', 'outcome'):
            value.pop(field)
    file = journal / (when - timedelta(seconds=1)).strftime('%Y-%m-%d') / (value['requestId'] + '.json')
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(value))
    return file


expired, recent, active = seed(31), seed(2), seed(40, 'started')
unknown = expired.parent / 'other-app.json'
unknown.write_text('{"personal": true}')
context = home / '.config/documenta-works/config.json'
inventory = home / '.local/share/documenta-works/synthetic-inventory.json'
hashes = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in (context, inventory, recent, active, unknown)}
env = {'HOME': str(home), 'PATH': '/home/davidwp/.local/bin:/usr/local/bin:/usr/bin:/bin',
       'LANG': 'C.UTF-8', 'PYTHONDONTWRITEBYTECODE': '1'}
script = root / 'dist/documenta-works-installer-0.2.7/bootstrap_install.py'
result = subprocess.run(['/usr/bin/python3', str(script), '--no-ui'], env=env,
                        input='s\n', capture_output=True, text=True, timeout=180, cwd='/tmp')
(out / 'update.log').write_text(result.stdout + result.stderr)
assert result.returncode == 0
assert not expired.exists()
assert hashes == {str(p): hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in hashes}
evidence = {'version': '0.2.7', 'updateExit': 0, 'expiredCompletedDeleted': True,
            'recentPreserved': True, 'startedPreserved': True, 'otherAppFilePreserved': True,
            'contextAndInventoryPreserved': True, 'oauth': False, 'modelSession': False,
            'platform': 'WSL2; all records synthetic'}
(out / 'results.json').write_text(json.dumps(evidence, indent=2))
print(json.dumps(evidence, indent=2))
