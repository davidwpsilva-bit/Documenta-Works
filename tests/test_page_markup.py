"""Tag balance checks for the self-contained pages."""

from html.parser import HTMLParser

import pytest

from documenta_works.chat_page import PAGE as CHAT_PAGE
from documenta_works.setup_page import PAGE as SETUP_PAGE

VOID_TAGS = {
    "meta", "link", "br", "hr", "img", "input", "path", "rect", "circle",
    "ellipse", "line", "polyline", "polygon", "source", "wbr",
}


class BalanceParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack = []
        self.errors = []

    def handle_starttag(self, tag, attrs):
        if tag not in VOID_TAGS:
            self.stack.append((tag, self.getpos()))

    def handle_endtag(self, tag):
        if tag in VOID_TAGS:
            return
        if not self.stack or self.stack[-1][0] != tag:
            self.errors.append(f"unexpected </{tag}> at {self.getpos()}; open: {self.stack[-1:]}")
            return
        self.stack.pop()


@pytest.mark.parametrize("name,page", [("chat", CHAT_PAGE), ("setup", SETUP_PAGE)])
def test_page_tags_are_balanced(name, page):
    parser = BalanceParser()
    parser.feed(page)
    parser.close()
    assert parser.errors == []
    assert parser.stack == []
