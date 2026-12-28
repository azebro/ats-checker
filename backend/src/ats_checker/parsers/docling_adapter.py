from __future__ import annotations

from io import BytesIO
from typing import Any

from ats_checker.core.errors import ParsingError
from ats_checker.core.models import FileFormat, ParseResult
from ats_checker.parsers.base import BaseParser

_LAYOUT_MODEL_REVISION = "8f39ad3c0b4c58e9c2d2c84a38465abf757272d8"

try:
    from docling.datamodel.base_models import ConversionStatus
    from docling.document_converter import DocumentConverter
    from docling_core.types.io import DocumentStream
except ImportError:  # pragma: no cover - exercised only when optional dependency is absent
    ConversionStatus = None  # type: ignore[assignment,misc]
    DocumentConverter = None  # type: ignore[assignment,misc]
    DocumentStream = None  # type: ignore[assignment,misc]


class DoclingAdapter(BaseParser):
    """Docling-backed parser for PDF/DOCX with plain-text fallback for TXT/RTF."""

    def __init__(self, converter: Any | None = None) -> None:
        self._converter = converter

    @property
    def converter(self) -> Any:
        if self._converter is None:
            if DocumentConverter is None:
                raise ImportError("Docling is not installed. Run `cd backend && uv sync`.")
            from docling.datamodel.base_models import InputFormat
            from docling.datamodel.layout_model_specs import DOCLING_LAYOUT_HERON
            from docling.datamodel.pipeline_options import LayoutOptions, PdfPipelineOptions
            from docling.document_converter import PdfFormatOption

            model = DOCLING_LAYOUT_HERON.model_copy(update={"revision": _LAYOUT_MODEL_REVISION})
            options = PdfPipelineOptions(layout_options=LayoutOptions(model_spec=model))
            self._converter = DocumentConverter(
                format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)}
            )
        return self._converter

    def parse(self, file: bytes, format: FileFormat) -> ParseResult:
        if format in {FileFormat.TXT, FileFormat.RTF}:
            text = file.decode("utf-8", errors="replace").strip()
            if not text:
                raise ParsingError("The text document is empty.")
            return ParseResult(
                raw_text=text,
                reading_order_text=text,
                format=format,
                page_count=1,
                metadata={"parser": "docling", "mode": "plain_text"},
            )

        if format not in {FileFormat.PDF, FileFormat.DOCX}:
            raise ParsingError(f"Docling does not support {format.value} files.")

        if DocumentStream is None or ConversionStatus is None:
            raise ImportError("Docling runtime is unavailable. Run `cd backend && uv sync`.")

        try:
            stream = DocumentStream(name=f"upload.{format.value}", stream=BytesIO(file))
            conversion = self.converter.convert(stream, raises_on_error=False)
        except Exception as exc:  # pragma: no cover - depends on upstream parser internals
            raise ParsingError(
                f"Docling failed to parse the {format.value} document.",
                details={"parser": "docling"},
            ) from exc

        status = getattr(conversion.status, "value", str(conversion.status))
        errors = [str(error) for error in conversion.errors]
        if conversion.status in {ConversionStatus.FAILURE, ConversionStatus.SKIPPED}:
            raise ParsingError(
                f"Docling could not parse the {format.value} document.",
                details={"parser": "docling", "status": status, "errors": errors},
            )

        raw_text = conversion.document.export_to_markdown().strip()
        reading_order_text = conversion.document.export_to_text().strip()
        if not (reading_order_text or raw_text):
            raise ParsingError(
                "Docling returned an empty document.",
                details={"parser": "docling", "status": status, "errors": errors},
            )

        page_count = len(conversion.pages) or max(1, reading_order_text.count("\f") + 1)
        return ParseResult(
            raw_text=raw_text or reading_order_text,
            reading_order_text=reading_order_text or raw_text,
            format=format,
            page_count=page_count,
            metadata={
                "parser": "docling",
                "status": status,
                "errors": errors,
                "page_count": page_count,
            },
        )

    def supports(self, format: FileFormat) -> bool:
        return format in {FileFormat.PDF, FileFormat.DOCX, FileFormat.TXT, FileFormat.RTF}
