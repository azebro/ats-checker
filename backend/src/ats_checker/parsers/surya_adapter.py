from __future__ import annotations

from io import BytesIO
from typing import Any

import pymupdf
from PIL import Image

from ats_checker.core.errors import ParsingError
from ats_checker.core.models import FileFormat, ParseResult
from ats_checker.parsers.base import BaseParser

try:
    from surya.common.surya.schema import TaskNames  # type: ignore[import-not-found]
    from surya.detection import DetectionPredictor  # type: ignore[import-not-found]
    from surya.foundation import FoundationPredictor  # type: ignore[import-not-found]
    from surya.recognition import RecognitionPredictor  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - optional runtime
    TaskNames = None
    DetectionPredictor = None
    FoundationPredictor = None
    RecognitionPredictor = None


class SuryaAdapter(BaseParser):
    """Surya OCR adapter for scanned PDFs or standalone images."""

    def __init__(self, gpu_endpoint: str | None = None) -> None:
        self.gpu_endpoint = gpu_endpoint
        self._foundation_predictor: Any | None = None
        self._detection_predictor: Any | None = None
        self._recognition_predictor: Any | None = None

    def _ensure_predictors(self) -> tuple[Any, Any, Any]:
        if (
            TaskNames is None
            or DetectionPredictor is None
            or FoundationPredictor is None
            or RecognitionPredictor is None
        ):
            raise ImportError(
                "Surya OCR is an optional GPU dependency. Install it with "
                "`cd backend && uv sync --extra gpu` on a machine with the required runtime."
            )

        if self._foundation_predictor is None:
            self._foundation_predictor = FoundationPredictor()
        if self._detection_predictor is None:
            self._detection_predictor = DetectionPredictor()
        if self._recognition_predictor is None:
            self._recognition_predictor = RecognitionPredictor(self._foundation_predictor)
        return (
            self._foundation_predictor,
            self._detection_predictor,
            self._recognition_predictor,
        )

    def _render_pages(self, file: bytes, format: FileFormat) -> list[Image.Image]:
        if format is FileFormat.IMAGE:
            source_image = Image.open(BytesIO(file))
            return [source_image.convert("RGB")]

        if format is not FileFormat.PDF:
            raise ParsingError("SuryaAdapter supports PDF and image inputs only.")

        images: list[Image.Image] = []
        with pymupdf.open(stream=file, filetype="pdf") as document:  # type: ignore[no-untyped-call]
            if document.needs_pass:
                raise ParsingError("Password-protected PDFs are not supported.")

            for page in document:
                pixmap = page.get_pixmap(  # type: ignore[no-untyped-call]
                    matrix=pymupdf.Matrix(2, 2),
                    alpha=False,
                )
                image: Image.Image = Image.frombytes(
                    "RGB",
                    (pixmap.width, pixmap.height),
                    pixmap.samples,
                )
                images.append(image)
        return images

    def parse(self, file: bytes, format: FileFormat) -> ParseResult:
        _, detection_predictor, recognition_predictor = self._ensure_predictors()

        try:
            images = self._render_pages(file, format)
            if not images:
                raise ParsingError("No pages were rendered for OCR.")

            task_names = [TaskNames.ocr_with_boxes] * len(images)
            predictions = recognition_predictor(
                images,
                task_names=task_names,
                det_predictor=detection_predictor,
                highres_images=images,
                math_mode=False,
            )
        except ImportError:
            raise
        except ParsingError:
            raise
        except Exception as exc:  # pragma: no cover - depends on Surya runtime/device setup
            raise ParsingError(
                "Surya OCR failed. Ensure the optional GPU runtime is installed and accessible.",
                details={"parser": "surya", "gpu_endpoint": self.gpu_endpoint},
            ) from exc

        page_texts: list[str] = []
        confidences: list[float] = []
        line_count = 0
        for prediction in predictions:
            lines = [line for line in prediction.text_lines if line.text.strip()]
            page_texts.append("\n".join(line.text for line in lines))
            confidences.extend(
                float(line.confidence) for line in lines if line.confidence is not None
            )
            line_count += len(lines)

        text = "\n\n".join(chunk for chunk in page_texts if chunk).strip()
        if not text:
            raise ParsingError("Surya OCR returned no text.")

        average_confidence = sum(confidences) / len(confidences) if confidences else None
        return ParseResult(
            raw_text=text,
            reading_order_text=text,
            format=format,
            page_count=len(images),
            ocr_used=True,
            ocr_confidence=average_confidence,
            metadata={
                "parser": "surya",
                "gpu_endpoint": self.gpu_endpoint,
                "page_count": len(images),
                "line_count": line_count,
            },
        )

    def supports(self, format: FileFormat) -> bool:
        return format in {FileFormat.IMAGE, FileFormat.PDF}
