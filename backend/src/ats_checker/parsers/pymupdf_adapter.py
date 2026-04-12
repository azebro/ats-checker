from __future__ import annotations

import re

import pymupdf
import pymupdf4llm  # type: ignore[import-untyped]

from ats_checker.core.errors import ParsingError
from ats_checker.core.models import FileFormat, ParseResult
from ats_checker.parsers.base import BaseParser


class PyMuPDFAdapter(BaseParser):
    """PyMuPDF4LLM fallback parser for multi-column PDFs."""

    def _markdown_to_text(self, markdown: str) -> str:
        text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", markdown)
        text = re.sub(r"^[#>\-\*\s]+", "", text, flags=re.MULTILINE)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def parse(self, file: bytes, format: FileFormat) -> ParseResult:
        if format is not FileFormat.PDF:
            raise ParsingError("PyMuPDFAdapter only supports PDF files.")

        try:
            with pymupdf.open(stream=file, filetype="pdf") as document:  # type: ignore[no-untyped-call]
                if document.needs_pass:
                    raise ParsingError("Password-protected PDFs are not supported.")

                markdown = str(
                    pymupdf4llm.to_markdown(
                        document,
                        page_separators=True,
                        force_text=True,
                        show_progress=False,
                    )
                ).strip()
                reading_order_text = self._markdown_to_text(markdown)
                if not (markdown or reading_order_text):
                    raise ParsingError("PyMuPDF4LLM returned no extractable text.")

                metadata = {
                    "parser": "pymupdf4llm",
                    "page_count": document.page_count,
                    "pdf_metadata": {
                        key: value for key, value in document.metadata.items() if value
                    },
                    "extraction_mode": "multi_column_fallback",
                }
                return ParseResult(
                    raw_text=markdown or reading_order_text,
                    reading_order_text=reading_order_text or markdown,
                    format=format,
                    page_count=document.page_count,
                    metadata=metadata,
                )
        except ParsingError:
            raise
        except Exception as exc:  # pragma: no cover - depends on parser/runtime specifics
            raise ParsingError(
                "PyMuPDF4LLM failed to parse the PDF.",
                details={"parser": "pymupdf4llm"},
            ) from exc

    def supports(self, format: FileFormat) -> bool:
        return format is FileFormat.PDF
