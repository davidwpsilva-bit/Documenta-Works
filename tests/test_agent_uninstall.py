from test_agent_release import bundle
from documenta_works.release import activate_release
from documenta_works.uninstall import uninstall


def test_only_matching_owned_files_removed(tmp_path):
    args = bundle(tmp_path)
    root = tmp_path / "releases"
    installed = activate_release(*args, releases=root)
    unknown = installed / "personal.txt"
    unknown.write_text("keep")
    data = tmp_path / "data"
    data.mkdir()
    (data / "inventory.json").write_text("keep")
    result = uninstall(installed, args[1], args[2], args[3])
    assert result["removed"] == ["documenta_works/main.py"]
    assert unknown.read_text() == "keep"
    assert (data / "inventory.json").read_text() == "keep"


def test_changed_and_symlink_files_preserved(tmp_path):
    args = bundle(tmp_path)
    installed = activate_release(*args, releases=tmp_path / "releases")
    owned = installed / "documenta_works/main.py"
    owned.write_text("personal edit")
    assert uninstall(installed, args[1], args[2], args[3])["preserved"] == [
        "documenta_works/main.py"
    ]
    owned.unlink()
    other = tmp_path / "other"
    other.write_text("safe")
    owned.symlink_to(other)
    uninstall(installed, args[1], args[2], args[3])
    assert other.read_text() == "safe"
    assert owned.is_symlink()
