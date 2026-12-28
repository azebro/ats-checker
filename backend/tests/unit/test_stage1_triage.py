from __future__ import annotations

import zipfile
from io import BytesIO

import pytest

from ats_checker.core.errors import FileValidationError, ParsingError
from ats_checker.core.models import FileFormat, FileInput, ParseResult
from ats_checker.parsers.base import BaseParser, ParserRouter, detect_file_format
from ats_checker.parsers.docling_adapter import DoclingAdapter
from ats_checker.pipeline.stage1_triage import FileTriage, FileTriageStage

pytestmark = pytest.mark.unit

PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"


def test_docling_pdf_layout_uses_pinned_model_revision() -> None:
    from docling.datamodel.base_models import InputFormat

    converter = DoclingAdapter().converter
    model = converter.format_to_options[InputFormat.PDF].pipeline_options.layout_options.model_spec
    assert model.repo_id == "docling-project/docling-layout-heron"
    assert model.revision == "8f39ad3c0b4c58e9c2d2c84a38465abf757272d8"
    assert InputFormat.DOCX in converter.allowed_formats


def make_docx_bytes() -> bytes:
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, mode="w") as archive:
        archive.writestr("[Content_Types].xml", "<Types></Types>")
        archive.writestr(
            "word/document.xml",
            "<w:document><w:body><w:p><w:r><w:t>Hello</w:t></w:r></w:p></w:body></w:document>",
        )
    return buffer.getvalue()


class MockParser(BaseParser):
    def __init__(
        self,
        *,
        supported: set[FileFormat],
        result: ParseResult | None = None,
        error: Exception | None = None,
        parser_name: str = "mock",
    ) -> None:
        self.supported = supported
        self.result = result
        self.error = error
        self.parser_name = parser_name
        self.calls = 0

    def parse(self, file: bytes, format: FileFormat) -> ParseResult:
        self.calls += 1
        if self.error is not None:
            raise self.error
        if self.result is not None:
            return self.result
        text = f"{self.parser_name} parsed {format.value}"
        return ParseResult(
            raw_text=text,
            reading_order_text=text,
            format=format,
            metadata={"parser": self.parser_name},
        )

    def supports(self, format: FileFormat) -> bool:
        return format in self.supported


@pytest.mark.parametrize(
    ("filename", "content", "content_type", "expected"),
    [
        ("cv.pdf", PDF_BYTES, "application/pdf", FileFormat.PDF),
        ("cv.docx", make_docx_bytes(), "application/octet-stream", FileFormat.DOCX),
        ("cv.txt", b"Jane Doe\nPython", "text/plain", FileFormat.TXT),
        ("cv.bin", b"\x00\x01\x02\x03", "application/octet-stream", FileFormat.UNKNOWN),
    ],
)
def test_detect_file_format_supports_expected_inputs(
    filename: str, content: bytes, content_type: str, expected: FileFormat
) -> None:
    detection = detect_file_format(content, filename, content_type=content_type)
    assert detection.format is expected


def test_detect_file_format_prefers_magic_bytes_over_extension() -> None:
    parser = MockParser(supported={FileFormat.PDF}, parser_name="pdf")
    triage = FileTriage(router=ParserRouter([parser]))
    result = triage.process(
        FileInput(content=PDF_BYTES, filename="resume.txt", content_type="text/plain")
    )

    assert result.format is FileFormat.PDF
    assert any("extension does not match" in warning for warning in result.metadata["warnings"])


def test_encoding_detection_decodes_utf16_text() -> None:
    triage = FileTriage(router=ParserRouter([]))
    result = triage.process(
        FileInput(
            content="Résumé\nCafé".encode("utf-16"),
            filename="resume.txt",
            content_type="text/plain",
        )
    )

    assert "Résumé" in result.raw_text
    assert "utf" in result.encoding.lower()


def test_file_size_validation_warns_in_warning_zone() -> None:
    triage = FileTriage(router=ParserRouter([]))
    result = triage.process(
        FileInput(
            content=b"A" * (2 * 1024 * 1024 + 1),
            filename="large.txt",
            content_type="text/plain",
        )
    )

    assert result.metadata["size_bytes"] > 2 * 1024 * 1024
    assert result.metadata["warnings"]


def test_file_size_validation_rejects_over_limit() -> None:
    triage = FileTriage(router=ParserRouter([]))

    with pytest.raises(FileValidationError, match="5MB"):
        triage.process(
            FileInput(
                content=b"A" * (5 * 1024 * 1024 + 1),
                filename="too-large.txt",
                content_type="text/plain",
            )
        )


def test_parser_router_falls_back_when_primary_parser_fails() -> None:
    primary = MockParser(
        supported={FileFormat.PDF},
        error=ParsingError("Docling failed"),
        parser_name="primary",
    )
    fallback = MockParser(
        supported={FileFormat.PDF},
        result=ParseResult(
            raw_text="Recovered text",
            reading_order_text="Recovered text",
            metadata={"parser": "fallback"},
        ),
        parser_name="fallback",
    )
    router = ParserRouter([primary, fallback])

    result = router.route(PDF_BYTES, "resume.pdf", content_type="application/pdf")

    assert result.raw_text == "Recovered text"
    assert result.metadata["fallback_used"] is True
    assert result.metadata["attempted_parsers"] == ["MockParser", "MockParser"]
    assert primary.calls == 1
    assert fallback.calls == 1


def test_parser_router_raises_when_all_parsers_fail() -> None:
    router = ParserRouter(
        [
            MockParser(
                supported={FileFormat.PDF},
                error=ParsingError("corrupt file"),
                parser_name="broken",
            )
        ]
    )

    with pytest.raises(ParsingError, match="No parser could handle"):
        router.route(PDF_BYTES, "resume.pdf", content_type="application/pdf")


def test_file_triage_raises_on_empty_input() -> None:
    triage = FileTriage(router=ParserRouter([]))

    with pytest.raises(FileValidationError, match="empty"):
        triage.process(FileInput(content=b"", filename="empty.txt", content_type="text/plain"))


def test_file_triage_populates_parse_result_metadata() -> None:
    parser = MockParser(
        supported={FileFormat.PDF},
        result=ParseResult(raw_text="Jane Doe", reading_order_text="Jane Doe"),
    )
    triage = FileTriage(router=ParserRouter([parser]))
    result = triage.process(
        FileInput(content=PDF_BYTES, filename="resume.pdf", content_type="application/pdf")
    )

    assert result.format is FileFormat.PDF
    assert result.encoding == "binary"
    assert result.metadata["filename"] == "resume.pdf"
    assert result.metadata["content_type"] == "application/pdf"
    assert result.metadata["detected_mime_type"] == "application/pdf"
    assert result.metadata["market_profile"] == "uk"
    assert result.metadata["size_bytes"] == len(PDF_BYTES)


def test_file_triage_propagates_parser_errors() -> None:
    triage = FileTriage(
        router=ParserRouter(
            [MockParser(supported={FileFormat.PDF}, error=ParsingError("broken document"))]
        )
    )

    with pytest.raises(ParsingError, match="No parser could handle"):
        triage.process(
            FileInput(content=PDF_BYTES, filename="resume.pdf", content_type="application/pdf")
        )


def test_file_triage_stage_run_remains_compatible() -> None:
    stage = FileTriageStage(router=ParserRouter([]))

    result = stage.run(
        FileInput(
            content=b"Jane Doe\nPython\nSQL",
            filename="resume.txt",
            content_type="text/plain",
        )
    )

    assert "Jane Doe" in result.raw_text
    assert result.metadata["filename"] == "resume.txt"
