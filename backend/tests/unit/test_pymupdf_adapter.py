from __future__ import annotations

import pytest

from ats_checker.core.errors import ParsingError
from ats_checker.core.models import FileFormat
from ats_checker.parsers.pymupdf_adapter import PyMuPDFAdapter

pytestmark = pytest.mark.unit


def _make_pdf(text: str = "Hello World") -> bytes:
    import pymupdf

    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text, fontsize=11)
    return doc.tobytes()


class TestMarkdownToText:
    def test_strips_markdown_links(self) -> None:
        adapter = PyMuPDFAdapter()
        result = adapter._markdown_to_text("[click here](http://example.com)")
        assert "click here" in result
        assert "http" not in result

    def test_strips_heading_markers(self) -> None:
        adapter = PyMuPDFAdapter()
        result = adapter._markdown_to_text("# Heading\nSome text")
        assert "Heading" in result

    def test_collapses_multiple_newlines(self) -> None:
        adapter = PyMuPDFAdapter()
        result = adapter._markdown_to_text("a\n\n\n\n\nb")
        assert "\n\n\n" not in result


class TestParse:
    def test_rejects_non_pdf(self) -> None:
        adapter = PyMuPDFAdapter()
        with pytest.raises(ParsingError, match="only supports PDF"):
            adapter.parse(b"not a pdf", FileFormat.DOCX)

    def test_parses_simple_pdf(self) -> None:
        adapter = PyMuPDFAdapter()
        pdf_bytes = _make_pdf("Hello World")
        result = adapter.parse(pdf_bytes, FileFormat.PDF)
        assert "Hello" in result.raw_text or "Hello" in result.reading_order_text
        assert result.format is FileFormat.PDF
        assert result.metadata["parser"] == "pymupdf4llm"

    def test_password_protected_raises(self) -> None:
        import pymupdf

        doc = pymupdf.open()
        doc.new_page()
        encrypted = doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="secret")

        adapter = PyMuPDFAdapter()
        with pytest.raises(ParsingError, match="Password-protected"):
            adapter.parse(encrypted, FileFormat.PDF)


class TestSupports:
    def test_supports_pdf(self) -> None:
        adapter = PyMuPDFAdapter()
        assert adapter.supports(FileFormat.PDF) is True

    def test_does_not_support_docx(self) -> None:
        adapter = PyMuPDFAdapter()
        assert adapter.supports(FileFormat.DOCX) is False
