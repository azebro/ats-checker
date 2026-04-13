from __future__ import annotations

import zipfile
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

try:
    import magic
except ImportError:  # pragma: no cover - libmagic may be unavailable in CI
    magic = None  # type: ignore[assignment]

from ats_checker.core.errors import ParsingError
from ats_checker.core.models import FileFormat, ParseResult

PDF_MIME_TYPES = {"application/pdf"}
DOCX_MIME_TYPES = {
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/zip",
    "application/x-zip-compressed",
}
TEXT_MIME_PREFIXES = ("text/",)
IMAGE_MIME_PREFIXES = ("image/",)


@dataclass(frozen=True, slots=True)
class FileDetectionResult:
    """Combined extension and MIME-based detection outcome."""

    format: FileFormat
    mime_type: str
    extension: str
    extension_format: FileFormat
    magic_format: FileFormat

    @property
    def has_mismatch(self) -> bool:
        known_formats = {self.extension_format, self.magic_format} - {FileFormat.UNKNOWN}
        return len(known_formats) > 1 and self.extension_format != self.magic_format


class BaseParser(ABC):
    """Abstract parser contract for all document ingestion backends."""

    @abstractmethod
    def parse(self, file: bytes, format: FileFormat) -> ParseResult:
        """Parse the supplied bytes into a `ParseResult`."""

    @abstractmethod
    def supports(self, format: FileFormat) -> bool:
        """Return whether the parser supports the given format."""


def format_from_extension(filename: str) -> FileFormat:
    """Infer the declared file format from the filename suffix."""

    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        return FileFormat.PDF
    if suffix == ".docx":
        return FileFormat.DOCX
    if suffix == ".txt":
        return FileFormat.TXT
    if suffix == ".rtf":
        return FileFormat.RTF
    if suffix in {".png", ".jpg", ".jpeg", ".tif", ".tiff"}:
        return FileFormat.IMAGE
    return FileFormat.UNKNOWN


def _looks_like_docx(file: bytes) -> bool:
    try:
        with zipfile.ZipFile(BytesIO(file)) as archive:
            names = set(archive.namelist())
    except (OSError, zipfile.BadZipFile):
        return False

    return "[Content_Types].xml" in names and any(name.startswith("word/") for name in names)


# Maximum allowed decompression ratio to prevent zip bombs
_MAX_DECOMPRESSION_RATIO = 100
_MAX_DECOMPRESSED_SIZE = 50 * 1024 * 1024  # 50 MB
_MACRO_EXTENSIONS = {".bin", ".xlsm", ".docm", ".pptm"}
_MACRO_CONTENT_TYPES = {"application/vnd.ms-office.vbaproject"}


def check_docx_safety(file: bytes) -> list[str]:
    """Inspect a DOCX zip archive for macros and decompression bombs.

    Returns a list of rejection reasons (empty means safe).
    """
    reasons: list[str] = []
    try:
        with zipfile.ZipFile(BytesIO(file)) as archive:
            total_compressed = max(sum(info.compress_size for info in archive.infolist()), 1)
            total_uncompressed = sum(info.file_size for info in archive.infolist())

            if total_uncompressed > _MAX_DECOMPRESSED_SIZE:
                reasons.append(
                    f"Uncompressed size ({total_uncompressed} bytes) exceeds "
                    f"safety limit ({_MAX_DECOMPRESSED_SIZE} bytes)."
                )
            if total_uncompressed / total_compressed > _MAX_DECOMPRESSION_RATIO:
                reasons.append(
                    f"Decompression ratio ({total_uncompressed / total_compressed:.0f}:1) "
                    f"exceeds safety limit ({_MAX_DECOMPRESSION_RATIO}:1)."
                )

            for info in archive.infolist():
                name_lower = info.filename.lower()
                suffix = Path(name_lower).suffix
                if suffix in _MACRO_EXTENSIONS or "vbaproject" in name_lower:
                    reasons.append(f"Macro or VBA content detected: {info.filename}")
                    break

            content_types_xml = archive.read("[Content_Types].xml").decode(
                "utf-8", errors="replace"
            )
            for macro_ct in _MACRO_CONTENT_TYPES:
                if macro_ct in content_types_xml.lower():
                    reasons.append(
                        f"Macro content type detected in [Content_Types].xml: {macro_ct}"
                    )
                    break
    except zipfile.BadZipFile:
        reasons.append("File is not a valid ZIP/DOCX archive.")
    except OSError:
        pass
    return reasons


def _format_from_mime(mime_type: str) -> FileFormat:
    lowered = mime_type.lower()
    if lowered in PDF_MIME_TYPES:
        return FileFormat.PDF
    if lowered in DOCX_MIME_TYPES:
        return FileFormat.DOCX
    if lowered.startswith(TEXT_MIME_PREFIXES):
        return FileFormat.TXT
    if lowered in {"application/rtf", "text/rtf"}:
        return FileFormat.RTF
    if lowered.startswith(IMAGE_MIME_PREFIXES):
        return FileFormat.IMAGE
    return FileFormat.UNKNOWN


def detect_file_format(
    file: bytes, filename: str, *, content_type: str | None = None
) -> FileDetectionResult:
    """Detect a file format using magic bytes first and extension second."""

    extension = Path(filename).suffix.lower()
    extension_format = format_from_extension(filename)
    mime_type = "application/octet-stream"

    if file.startswith(b"%PDF-"):
        mime_type = "application/pdf"
    else:
        if magic is not None:
            try:
                mime_type = str(magic.from_buffer(file[:4096], mime=True))
            except Exception:
                mime_type = content_type or "application/octet-stream"
        else:
            mime_type = content_type or "application/octet-stream"

    magic_format = _format_from_mime(mime_type)

    if magic_format is FileFormat.UNKNOWN and _looks_like_docx(file):
        magic_format = FileFormat.DOCX
        mime_type = (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )

    detected_format = magic_format
    if detected_format is FileFormat.UNKNOWN and content_type:
        detected_format = _format_from_mime(content_type)
    if detected_format is FileFormat.UNKNOWN:
        detected_format = extension_format

    return FileDetectionResult(
        format=detected_format,
        mime_type=mime_type,
        extension=extension,
        extension_format=extension_format,
        magic_format=magic_format,
    )


class ParserRouter:
    """Routes files to compatible parsers and falls back when needed."""

    def __init__(self, parsers: Sequence[BaseParser]) -> None:
        self.parsers = list(parsers)

    def inspect(
        self, filename: str, file: bytes | None = None, *, content_type: str | None = None
    ) -> FileDetectionResult:
        return detect_file_format(file or b"", filename, content_type=content_type)

    def detect_format(
        self, filename: str, file: bytes | None = None, *, content_type: str | None = None
    ) -> FileFormat:
        return self.inspect(filename, file, content_type=content_type).format

    def route(
        self, file: bytes, filename: str, *, content_type: str | None = None
    ) -> ParseResult:
        inspection = self.inspect(filename, file, content_type=content_type)
        detected_format = inspection.format
        attempted: list[str] = []
        errors: list[str] = []

        for parser in self.parsers:
            if parser.supports(detected_format):
                attempted.append(parser.__class__.__name__)
                try:
                    result = parser.parse(file, detected_format)
                except (ImportError, ParsingError, OSError, RuntimeError, ValueError) as exc:
                    errors.append(f"{parser.__class__.__name__}: {exc}")
                    continue

                extracted_text = (result.reading_order_text or result.raw_text).strip()
                if not extracted_text:
                    errors.append(f"{parser.__class__.__name__}: parser returned empty text")
                    continue

                result.format = detected_format
                result.metadata["attempted_parsers"] = attempted.copy()
                result.metadata["fallback_used"] = len(attempted) > 1
                result.metadata.setdefault("detected_mime_type", inspection.mime_type)
                return result

        raise ParsingError(
            f"No parser could handle format: {detected_format.value}",
            details={"attempted_parsers": attempted, "errors": errors},
        )
