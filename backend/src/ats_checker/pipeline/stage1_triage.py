from __future__ import annotations

from charset_normalizer import from_bytes

from ats_checker.core.errors import FileValidationError, ParsingError
from ats_checker.core.models import FileFormat, FileInput, ParseResult
from ats_checker.parsers.base import ParserRouter
from ats_checker.parsers.docling_adapter import DoclingAdapter
from ats_checker.parsers.pymupdf_adapter import PyMuPDFAdapter
from ats_checker.parsers.surya_adapter import SuryaAdapter

WARNING_FILE_SIZE_BYTES = 2 * 1024 * 1024
MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024


class FileTriage:
    """Stage 1 file triage: validate, detect, and route document uploads."""

    def __init__(
        self,
        router: ParserRouter | None = None,
        *,
        warning_file_size_bytes: int = WARNING_FILE_SIZE_BYTES,
        max_file_size_bytes: int = MAX_FILE_SIZE_BYTES,
    ) -> None:
        self.router = router or ParserRouter(
            [DoclingAdapter(), PyMuPDFAdapter(), SuryaAdapter()]
        )
        self.warning_file_size_bytes = warning_file_size_bytes
        self.max_file_size_bytes = max_file_size_bytes

    def detect_encoding(self, content: bytes, format: FileFormat) -> str:
        """Detect textual encodings while treating binary formats as binary."""

        if format not in {FileFormat.TXT, FileFormat.UNKNOWN, FileFormat.RTF}:
            return "binary"

        match = from_bytes(content).best()
        if match and match.encoding:
            return match.encoding
        return "utf-8"

    def validate_file_size(self, size_bytes: int) -> list[str]:
        """Reject empty or oversized files and emit warnings for large uploads."""

        if size_bytes == 0:
            raise FileValidationError("Uploaded file is empty.")
        if size_bytes > self.max_file_size_bytes:
            raise FileValidationError(
                "Uploaded file exceeds the 5MB limit.",
                details={
                    "size_bytes": size_bytes,
                    "max_size_bytes": self.max_file_size_bytes,
                },
            )

        warnings: list[str] = []
        if size_bytes > self.warning_file_size_bytes:
            warnings.append(
                "File is larger than 2MB and may parse more slowly in downstream stages."
            )
        return warnings

    def _build_text_result(
        self, content: bytes, *, format: FileFormat, encoding: str
    ) -> ParseResult:
        try:
            text = content.decode(encoding, errors="replace").strip()
        except LookupError:
            encoding = "utf-8"
            text = content.decode(encoding, errors="replace").strip()

        if not text:
            raise ParsingError("The uploaded text document contained no readable content.")

        return ParseResult(
            raw_text=text,
            reading_order_text=text,
            format=format,
            encoding=encoding,
            page_count=1,
            metadata={"parser": "text"},
        )

    def process(self, file_input: FileInput) -> ParseResult:
        """Validate the upload, detect its format, and parse it with fallbacks."""

        warnings = self.validate_file_size(len(file_input.content))
        inspection = self.router.inspect(
            file_input.filename,
            file_input.content,
            content_type=file_input.content_type,
        )
        detected_format = inspection.format
        if detected_format is FileFormat.UNKNOWN:
            raise FileValidationError(
                f"Unsupported file format for '{file_input.filename}'.",
                details={
                    "filename": file_input.filename,
                    "content_type": file_input.content_type,
                    "mime_type": inspection.mime_type,
                },
            )

        if inspection.has_mismatch:
            warnings.append(
                "Filename extension does not match the detected file signature; "
                "using MIME sniffing."
            )

        encoding = self.detect_encoding(file_input.content, detected_format)
        if detected_format in {FileFormat.TXT, FileFormat.RTF}:
            result = self._build_text_result(
                file_input.content,
                format=detected_format,
                encoding=encoding,
            )
        else:
            result = self.router.route(
                file_input.content,
                file_input.filename,
                content_type=file_input.content_type,
            )

        result.format = detected_format
        if result.encoding in {"utf-8", "binary"}:
            result.encoding = encoding

        result.metadata.setdefault("filename", file_input.filename)
        result.metadata.setdefault("content_type", file_input.content_type)
        result.metadata.setdefault("size_bytes", len(file_input.content))
        result.metadata.setdefault(
            "market_profile", file_input.market_context.profile.profile_id
        )
        result.metadata.setdefault("extension", inspection.extension)
        result.metadata.setdefault("extension_format", inspection.extension_format.value)
        result.metadata.setdefault("magic_format", inspection.magic_format.value)
        result.metadata.setdefault("detected_mime_type", inspection.mime_type)
        existing_warnings = list(result.metadata.get("warnings", []))
        result.metadata["warnings"] = existing_warnings + warnings
        return result


class FileTriageStage(FileTriage):
    """Backward-compatible Stage 1 facade used by the pipeline orchestrator."""

    def run(self, file_input: FileInput) -> ParseResult:
        return self.process(file_input)
