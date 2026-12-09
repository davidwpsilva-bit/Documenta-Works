import hashlib
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest

from documenta_works.paths import resolve_paths
from documenta_works import shortcuts


def test_linux_install_update_remove(tmp_path):
    paths = resolve_paths(tmp_path)
    runtime = tmp_path / 'runtime espaço/py%"$`thon'
    result = shortcuts.install_shortcuts(paths, python=runtime)
    target = Path(result['shortcut'])
    assert target == tmp_path / '.local/share/applications/documenta-works.desktop'
    content = target.read_text()
    assert 'Terminal=false' in content
    assert '-I' in content and 'documenta_works.bootstrap' in content and '"open"' in content
    assert '%%' in content and '\\\\"' in content
    receipt = Path(result['receipt'])
    metadata = json.loads(receipt.read_text())
    assert metadata['sha256'] == hashlib.sha256(target.read_bytes()).hexdigest()
    assert shortcuts.install_shortcuts(paths, python=runtime) == result
    shortcuts.install_shortcuts(paths, python=tmp_path / 'new/python')
    assert 'new/python' in target.read_text()
    assert shortcuts.remove_shortcuts(paths)['removed'] == [str(target)]
    assert not target.exists() and not receipt.exists()
    assert shortcuts.remove_shortcuts(paths)['removed'] == []


@pytest.mark.parametrize('edited', [False, True])
def test_preserves_unknown_and_edited(tmp_path, edited):
    paths = resolve_paths(tmp_path)
    target = tmp_path / '.local/share/applications/documenta-works.desktop'
    if edited:
        shortcuts.install_shortcuts(paths, home=tmp_path)
    else:
        target.parent.mkdir(parents=True)
    target.write_text('personal')
    with pytest.raises(ValueError):
        shortcuts.install_shortcuts(paths, home=tmp_path)
    assert shortcuts.remove_shortcuts(paths)['removed'] == []
    assert target.read_text() == 'personal'


def test_windows_vbs_roundtrip_and_pythonw(tmp_path):
    home = tmp_path / 'Usuário "teste"'
    paths = resolve_paths(home, 'windows')
    runtime = home / 'Python space/python.exe'
    runtime.parent.mkdir(parents=True)
    runtime.touch()
    pythonw = runtime.with_name('pythonw.exe')
    pythonw.touch()
    result = shortcuts.install_shortcuts(paths, python=runtime)
    target = Path(result['shortcut'])
    assert target == home / 'AppData/Roaming/Microsoft/Windows/Start Menu/Programs/Documenta Works/Abrir Documenta Works.vbs'
    vbs = target.read_text(encoding='utf-16')
    line = next(line for line in vbs.splitlines() if '.Run ' in line)
    literal = line.split('.Run ', 1)[1].rsplit(', 0, False', 1)[0]
    decoded = literal[1:-1].replace('""', '"')
    assert decoded == subprocess.list2cmdline([str(pythonw), '-I', '-m', 'documenta_works.bootstrap', 'open'])
    assert 'WScript.Shell' in vbs
    assert shortcuts.remove_shortcuts(paths)['removed'] == [str(target)]


def test_context_precedence_and_no_unsafe_inference(tmp_path):
    paths = SimpleNamespace(config=tmp_path / 'config', data=tmp_path / 'data', launcher=tmp_path / 'bin/tool', home=tmp_path / 'inferred', platform='wsl')
    result = shortcuts.install_shortcuts(paths, home=tmp_path / 'explicit')
    assert str(tmp_path / 'explicit') in result['shortcut']
    opaque = SimpleNamespace(config=tmp_path / 'other', data=tmp_path / 'data', launcher=tmp_path / 'bin/tool')
    with pytest.raises(ValueError):
        shortcuts.install_shortcuts(opaque)
    with pytest.raises(ValueError):
        shortcuts.install_shortcuts(paths, python='relative/python')


def test_symlink_and_forged_receipt_preserved(tmp_path):
    paths = resolve_paths(tmp_path)
    result = shortcuts.install_shortcuts(paths)
    target, receipt = Path(result['shortcut']), Path(result['receipt'])
    other = tmp_path / 'personal'
    other.write_text('mine')
    target.unlink()
    target.symlink_to(other)
    with pytest.raises(ValueError):
        shortcuts.install_shortcuts(paths)
    assert shortcuts.remove_shortcuts(paths)['removed'] == []
    assert other.read_text() == 'mine'
    meta = json.loads(receipt.read_text())
    meta['shortcut'] = str(other)
    meta['sha256'] = hashlib.sha256(other.read_bytes()).hexdigest()
    receipt.write_text(json.dumps(meta))
    assert shortcuts.remove_shortcuts(paths)['removed'] == []
    assert other.exists()


def test_windows_runtime_fallback_and_paths_attributes(tmp_path):
    base = resolve_paths(tmp_path, 'windows')
    paths = SimpleNamespace(config=base.config, data=base.data, launcher=base.launcher,
                            home=tmp_path, platform='windows')
    runtime = tmp_path / 'runtime/python.exe'
    result = shortcuts.install_shortcuts(paths, python=runtime)
    assert 'python.exe' in Path(result['shortcut']).read_text(encoding='utf-16')
    assert 'pythonw.exe' not in Path(result['shortcut']).read_text(encoding='utf-16')


def test_unknown_receipt_and_symlink_parent_are_preserved(tmp_path):
    paths = resolve_paths(tmp_path)
    paths.config.mkdir(parents=True)
    receipt = paths.config / 'shortcuts.json'
    receipt.write_text('{broken')
    with pytest.raises(ValueError):
        shortcuts.install_shortcuts(paths)
    assert shortcuts.remove_shortcuts(paths)['preserved']
    assert receipt.read_text() == '{broken'
    receipt.unlink()
    outside = tmp_path / 'outside'
    outside.mkdir()
    (tmp_path / '.local').symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError):
        shortcuts.install_shortcuts(paths)
    assert list(outside.iterdir()) == []


@pytest.mark.parametrize('foreign_context', ['home', 'platform'])
def test_removal_rejects_valid_receipt_for_another_context(tmp_path, foreign_context):
    paths = resolve_paths(tmp_path / 'current', 'linux')
    artifacts = shortcuts.install_shortcuts(paths)
    receipt = Path(artifacts['receipt'])
    original = Path(artifacts['shortcut'])
    foreign_home = tmp_path / 'other-user' if foreign_context == 'home' else paths.home
    foreign_platform = 'linux' if foreign_context == 'home' else 'windows'
    relative = ('.local/share/applications/documenta-works.desktop'
                if foreign_platform == 'linux' else
                'AppData/Roaming/Microsoft/Windows/Start Menu/Programs/Documenta Works/Abrir Documenta Works.vbs')
    foreign = foreign_home / relative
    foreign.parent.mkdir(parents=True, exist_ok=True)
    foreign.write_bytes(b'other user file')
    metadata = json.loads(receipt.read_text())
    metadata.update(home=str(foreign_home), platform=foreign_platform,
                    shortcut=str(foreign), sha256=hashlib.sha256(foreign.read_bytes()).hexdigest())
    receipt.write_text(json.dumps(metadata))
    before = receipt.read_bytes()

    result = shortcuts.remove_shortcuts(paths)

    assert result == {'removed': [], 'preserved': [str(receipt)]}
    assert foreign.read_bytes() == b'other user file'
    assert original.exists()
    assert receipt.read_bytes() == before


@pytest.mark.parametrize('existing', [False, True])
def test_receipt_replace_failure_rolls_back_shortcut(tmp_path, monkeypatch, existing):
    paths = resolve_paths(tmp_path)
    target = tmp_path / '.local/share/applications/documenta-works.desktop'
    receipt = paths.config / 'shortcuts.json'
    if existing:
        shortcuts.install_shortcuts(paths, python=tmp_path / 'old/python')
        target.chmod(0o640)
    before_target = target.read_bytes() if existing else None
    before_receipt = receipt.read_bytes() if existing else None
    real_replace = shortcuts.os.replace

    def fail_receipt_replace(source, destination):
        if Path(destination) == receipt:
            raise OSError('simulated receipt write failure')
        return real_replace(source, destination)

    monkeypatch.setattr(shortcuts.os, 'replace', fail_receipt_replace)
    with pytest.raises(OSError, match='simulated receipt write failure'):
        shortcuts.install_shortcuts(paths, python=tmp_path / 'new/python')

    if existing:
        assert target.read_bytes() == before_target
        assert target.stat().st_mode & 0o777 == 0o640
        assert receipt.read_bytes() == before_receipt
    else:
        assert not target.exists()
        assert not receipt.exists()
    assert not list(target.parent.glob('.dw-shortcut-*'))
    assert not list(paths.config.glob('.dw-*'))
    assert not (paths.config / 'shortcuts.lock').exists()
