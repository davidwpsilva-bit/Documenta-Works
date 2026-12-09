"""Syntax check (node --check) of every inline script in the self-contained pages."""

import re
import shutil
import subprocess

import pytest

from documenta_works.chat_page import PAGE as CHAT_PAGE
from documenta_works.setup_page import PAGE as SETUP_PAGE

NODE = shutil.which("node")
SCRIPT = re.compile(r"<script\b[^>]*>(.*?)</script>", re.DOTALL | re.IGNORECASE)


def check_scripts(name, page, tmp_path):
    scripts = SCRIPT.findall(page)
    assert scripts, f"{name}: no inline script found"
    for index, source in enumerate(scripts):
        target = tmp_path / f"{name}-{index}.js"
        target.write_text(source, encoding="utf-8")
        result = subprocess.run(
            [NODE, "--check", str(target)], capture_output=True, text=True, timeout=60
        )
        assert result.returncode == 0, f"{name} script {index}: {result.stderr}"


@pytest.mark.skipif(NODE is None, reason="node is not installed")
@pytest.mark.parametrize("name,page", [("chat", CHAT_PAGE), ("setup", SETUP_PAGE)])
def test_inline_scripts_have_valid_syntax(name, page, tmp_path):
    check_scripts(name, page, tmp_path)


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_syntax_check_detects_missing_semicolon(tmp_path):
    broken = SETUP_PAGE.replace("showAssistantChoice(pick.locked);if(", "showAssistantChoice(pick.locked)if(")
    assert broken != SETUP_PAGE
    with pytest.raises(AssertionError, match="SyntaxError"):
        check_scripts("broken", broken, tmp_path)
