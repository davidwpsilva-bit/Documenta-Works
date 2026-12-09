"""Static boundaries for the self-contained chat surface."""

from html.parser import HTMLParser
import re
import shutil
import subprocess

import pytest

from documenta_works.chat_page import PAGE


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def test_csp_and_no_remote_assets_or_persistence():
    parser = PageParser()
    parser.feed(PAGE)
    for tag, attrs in parser.tags:
        if tag in {"style", "script"}:
            assert attrs["nonce"] == "__SESSION__"
        assert not any(key.startswith("on") for key in attrs)
        assert "src" not in attrs
        if tag == "a":
            assert attrs.get("href") in {"../", "../#configuracao"}
    for forbidden in ("innerHTML", "outerHTML", "eval(", "sessionStorage"):
        assert forbidden not in PAGE
    assert "@import" not in PAGE
    assert "url(" not in PAGE


def test_composer_and_accessible_non_live_transcript():
    parser = PageParser()
    parser.feed(PAGE)
    attrs = {a["id"]: a for _, a in parser.tags if "id" in a}
    assert attrs["message"]["maxlength"] == "900"
    assert attrs["status"]["role"] == "status"
    assert "aria-live" not in attrs["conversation"]
    assert attrs["send"]["disabled"] is None
    assert "100dvh" in PAGE
    assert "prefers-reduced-motion" in PAGE
    assert "prefers-reduced-transparency" in PAGE
    assert "event.isComposing" in PAGE
    assert "event.keyCode !== 229" in PAGE
    assert "event.shiftKey" in PAGE


def test_request_and_source_boundaries():
    assert "'X-Documenta-Session':token" in PAGE
    assert "action('send',{message:draft.trim()})" in PAGE
    assert "action('cancel',{})" in PAGE
    assert "action('clear',{})" in PAGE
    assert "fetch('./status'" in PAGE
    assert "['docs.google.com','drive.google.com']" in PAGE
    assert "url.username || url.password" in PAGE
    assert "url.port !== '443'" in PAGE
    assert "url.protocol !== 'https:'" in PAGE
    assert "renderSources(item.sources,shownSources)" in PAGE
    assert "requestedEpoch !== epoch" in PAGE
    assert "if(accepted)" in PAGE
    assert "!document.hidden" in PAGE
    assert "1200 * 2 **" in PAGE
    help_dialog = PAGE.split('id="help-dialog"')[1].split("</dialog>")[0]
    assert "Custos e privacidade" in help_dialog and "créditos do assistente escolhido" in help_dialog
    assert 'id="credits"' not in PAGE
    assert "Codex, Claude Code ou Kiro" in help_dialog
    assert "(provider.label || 'Assistente')" in PAGE


def test_inline_javascript_syntax():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is unavailable for JavaScript syntax validation")
    script = _script()
    result = subprocess.run(
        [node, "--check"], input=script, text=True, capture_output=True, check=False
    )
    assert result.returncode == 0, result.stderr


def _script():
    return re.findall(r'<script nonce="__SESSION__">(.*?)</script>', PAGE, re.S)[-1]


def test_markdown_renderer_present_and_dom_only():
    script = _script()
    for name in ("function renderMarkdown", "function mdInline", "function mdTable", "function markdownToPlain"):
        assert name in script
    for forbidden in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
        assert forbidden not in script
    script.encode("cp1252")
    assert "item.rawText = done ? markdownToPlain(" in script


def test_markdown_renderer_in_minimal_dom():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is unavailable")
    script = _script()
    start = script.index("const MD_INLINE")
    end = script.index("function firstSourceHref")
    harness = r"""
class N { constructor(t){this.tag=t;this.children=[];this.className='';this.attrs={};}
 append(...c){for(const x of c)this.children.push(typeof x==='string'?{tag:'#text',textContent:x}:x);}
 get lastElementChild(){return this.children.filter(c=>c.tag!=='#text').pop()||null;}
 set textContent(v){this.children=[{tag:'#text',textContent:String(v)}];}
 get textContent(){return this.children.map(c=>c.textContent).join('');}
 replaceChildren(...c){this.children=[];for(const x of c){if(x.children&&x.tag==='#frag')this.children.push(...x.children);else this.children.push(x);}} }
const document={createElement:t=>new N(t),createTextNode:t=>({tag:'#text',textContent:t}),createDocumentFragment:()=>{const f=new N('#frag');return f;}};
function element(tag,cls,content){const n=new N(tag);if(cls)n.className=cls;if(content!==undefined)n.textContent=content;return n;}
function sourceURL(raw){try{const u=new URL(raw);return u.protocol==='https:'&&u.hostname==='docs.google.com'?u.href:null;}catch{return null;}}
function citeButton(item,n){return element('button','cite','['+n+']');}
"""
    tail = r"""
function dump(n){return n.tag==='#text'?JSON.stringify(n.textContent):n.tag+'('+n.children.map(dump).join(',')+')';}
const out=new N('div');
const ctx={item:{},numbers:new Set(['1'])};
renderMarkdown(out,'### Titulo\n\nUm **forte** e *leve* com `x` [1] [9] snake_case_nome.pdf 2 * 3 * 4\n\n- a\n  - b\n- c\n\n1. um\n2. dois\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n**aberto',ctx);
console.log(dump(out));
console.log(markdownToPlain('### T\n**a** `b` [x](https://e.com)\n- i\n---\n| a | b |\n|---|---|\n| 1 | 2 |'));
"""
    result = subprocess.run([node, "-"], input=harness + script[start:end] + tail,
                            text=True, capture_output=True, check=False)
    assert result.returncode == 0, result.stderr
    tree, plain = result.stdout.split("\n", 1)
    assert tree.startswith('div(h3("Titulo")')
    assert 'strong("forte")' in tree and 'em("leve")' in tree and 'code("x")' in tree
    assert 'button("[1]")' in tree and '[9]' in tree
    assert 'snake_case_nome.pdf 2 * 3 * 4' in tree
    assert 'ul(li("a",ul(li("b"))),li("c"))' in tree
    assert 'ol(li("um"),li("dois"))' in tree and 'th("a")' in tree and 'td("2")' in tree
    assert '"**aberto"' in tree
    assert plain.strip() == "T\na `b`".replace("`", "") + " x\n- i\na | b\n1 | 2"


def test_theme_contract_and_enter_shortcuts():
    head = PAGE.split("</head>")[0]
    assert "localStorage.getItem('dw-theme')" in head and "data-theme" in head
    assert "html[data-theme=light]" in PAGE and "#260d44" in PAGE
    assert 'aria-pressed="false"' in PAGE and "Usar tema escuro" in PAGE
    assert "Enter envia · Shift+Enter nova linha" in PAGE
    assert "(pointer:coarse)" in PAGE and "touchLayout.matches" in PAGE
    for script in re.findall(r'<script nonce="__SESSION__">(.*?)</script>', PAGE, re.S):
        if "dw-theme" in script and "applyTheme" not in script:
            assert script.isascii()


def test_source_cards_are_typed_flat_and_ascii():
    script = _script()
    for name in ("function sourceKind", "function sourceIcon", "source-open", "kind-sheet"):
        assert name in script or name in PAGE
    assert "o nome foi lido" in script
    assert "contentRead === false" in script
    script[script.index("const KIND_TEXT"):script.index("function warningIcon")].encode("ascii")
    assert ".source{position:relative" in PAGE
    assert ".source,.suggestions" not in PAGE.split("</style>")[0].split("@supports not")[1]
    assert ".message .sources{display:none}" in PAGE
    assert "complete:''" in script
    assert "item.status.hidden = !stateText;" in script
    assert "renderSources(panelList, item ? item.data : []);" in script
    assert 'id="mention-menu"' in PAGE and 'id="mention-chips"' in PAGE
    assert "fetch('./documents?q='" in script
    assert "payload.fileIds = activeFiles.map(m => m.id)" in script
    assert "payload.folderIds = activeFolders.map(m => m.id)" in script
    assert "user-mention-card" in PAGE and "user-mention-card.is-folder" in PAGE and "renderUserMentions" in script
    assert "kind-folder" in PAGE and "mention-chip.is-folder" in PAGE and "mention-opt.is-folder" in PAGE
    assert 'id="save-chat"' in PAGE and 'id="saved-chats-section"' in PAGE
    assert "action('save',{})" in script and "action('load',{chatId:chat.id})" in script and "action('delete',{chatId:chat.id})" in script
