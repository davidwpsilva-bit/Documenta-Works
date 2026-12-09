"""Real PTY demo/update using the synthetic HOME from the previous isolated test."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import pty
import select
import struct
import subprocess
import termios
import time

ROOT = Path('/home/davidwp/smart-folder-local-only')
OUT = ROOT / 'docs/implementation/artefatos-mcp-0.2.5'
OUT.mkdir(parents=True, exist_ok=True)
previous = json.loads((ROOT / 'docs/implementation/artefatos-mcp-0.2.4/results.json').read_text())
home = Path(previous['temporaryHome'])
config = home / '.config/documenta-works/config.json'
inventory = home / '.local/share/documenta-works/synthetic-inventory.json'
before = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in (config, inventory)}
script = ROOT / 'dist/documenta-works-installer-0.2.5/bootstrap_install.py'
env = {'HOME': str(home), 'PATH': '/home/davidwp/.local/bin:/usr/local/bin:/usr/bin:/bin',
       'TERM': 'xterm-256color', 'COLUMNS': '90', 'LINES': '30', 'LANG': 'C.UTF-8', 'PYTHONUNBUFFERED': '1'}


def run(name, args, consent=False):
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 30, 90, 0, 0))
    child = subprocess.Popen(['/usr/bin/python3', str(script), *args], stdin=slave,
                             stdout=slave, stderr=slave, env=env, cwd='/tmp', close_fds=True)
    os.close(slave)
    data = bytearray()
    sent = False
    deadline = time.monotonic() + 180
    try:
        while True:
            if time.monotonic() > deadline:
                child.kill()
                raise TimeoutError(name)
            ready, _, _ = select.select([master], [], [], .25)
            if ready:
                try:
                    block = os.read(master, 65536)
                except OSError:
                    break
                if not block:
                    break
                data.extend(block)
                if consent and not sent and b'Autoriza preparar' in data:
                    os.write(master, b's\n')
                    sent = True
            elif child.poll() is not None:
                break
        code = child.wait(timeout=5)
    finally:
        os.close(master)
        if child.poll() is None:
            child.kill()
            child.wait()
    (OUT / (name + '.ansi')).write_bytes(data)
    assert code == 0, code
    assert b'\x1b[?25l' in data and data.endswith(b'\x1b[?25h'), 'cursor restore'
    assert b'[ OK ]' in data
    return {'exit': code, 'ansiPanel': True, 'cursorRestored': True}


results = {'demo': run('01-demo-pty', ['--demo']), 'update': run('02-update-pty', [], True)}
assert before == {str(p): hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in before}
receipt = json.loads((home / '.config/documenta-works/install.json').read_text())
assert receipt['version'] == '0.2.5' and receipt['previous_version'] == '0.2.4'
results.update(configAndInventoryPreserved=True, googleOAuth=False, modelSession=False,
               platform='WSL2 PTY 90x30; no native Windows test')
(OUT / 'results.json').write_text(json.dumps(results, indent=2))
print(json.dumps(results, indent=2))
