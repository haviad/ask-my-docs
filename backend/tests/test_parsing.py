import pytest

from app.parsing import Page, UnsupportedFile, parse
from tests.conftest import make_pdf


def test_markdown_is_one_page_without_a_number():
    assert parse("notes.md", b"# Title\n\nBody") == [Page("# Title\n\nBody", None)]


def test_markdown_extension_is_not_case_sensitive():
    assert parse("NOTES.MD", b"text")[0].text == "text"


def test_markdown_drops_a_utf8_bom():
    assert parse("n.md", "﻿hello".encode("utf-8"))[0].text == "hello"


@pytest.mark.parametrize("data", [b"", b"   \n"])
def test_empty_markdown_is_refused(data):
    with pytest.raises(UnsupportedFile, match="empty"):
        parse("n.md", data)


def test_markdown_that_is_not_utf8_is_refused():
    with pytest.raises(UnsupportedFile, match="UTF-8"):
        parse("n.md", b"\xff\xfe\x00bad")


@pytest.mark.parametrize("name", ["a.docx", "a.txt", "a", "a.pdf.exe"])
def test_other_types_are_refused(name):
    with pytest.raises(UnsupportedFile, match="PDF and markdown"):
        parse(name, b"data")


def test_pdf_pages_are_numbered_from_one():
    pages = parse("r.pdf", make_pdf(["First page text", "Second page text", "Third page text"]))
    assert [(p.number, p.text) for p in pages] == [
        (1, "First page text"),
        (2, "Second page text"),
        (3, "Third page text"),
    ]


def test_pdf_blank_page_is_skipped_but_numbers_stay_true():
    pages = parse("r.pdf", make_pdf(["One", "", "Three"]))
    assert [p.number for p in pages] == [1, 3]


def test_pdf_without_any_text_is_refused():
    with pytest.raises(UnsupportedFile, match="no text"):
        parse("scan.pdf", make_pdf(["", ""]))


def test_broken_pdf_is_refused():
    with pytest.raises(UnsupportedFile, match="could not be read"):
        parse("bad.pdf", b"%PDF-1.4 this is not a real pdf")
