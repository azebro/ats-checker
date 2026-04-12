from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from time import perf_counter
from collections.abc import Awaitable, Callable
from typing import Any
from uuid import uuid4

import uvicorn
from fastapi import (
    FastAPI,
    File,
    Form,
    HTTPException,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ats_checker.core.config import get_settings
from ats_checker.core.errors import (
    ATSCheckerError,
    FileValidationError,
    JobNotFoundError,
    ParsingError,
)
from ats_checker.core.models import (
    FileFormat,
    FileInput,
    MarketContext,
    MarketProfile,
    ValidationJob,
)
from ats_checker.parsers.base import check_docx_safety, detect_file_format
from ats_checker.pipeline.jobs import JobManager
from ats_checker.pipeline.orchestrator import PipelineOrchestrator
from ats_checker.pipeline.stage1_triage import MAX_FILE_SIZE_BYTES, FileTriageStage
from ats_checker.pipeline.stage2_layout import LayoutAnalysisStage
from ats_checker.pipeline.stage3_extraction import EntityExtractionStage
from ats_checker.pipeline.stage4_matching import JDMatchingStage
from ats_checker.pipeline.stage5_scoring import ScoringStage

settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("ats_checker.api")

app = FastAPI(title=settings.app_name, version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.is_development else settings.allowed_origins,
    allow_credentials=not settings.is_development,
    allow_methods=["*"],
    allow_headers=["*"],
)

job_manager = JobManager()
orchestrator = PipelineOrchestrator(job_manager)

_ALLOWED_EXTENSIONS = {".pdf", ".docx"}
_SUPPORTED_FORMATS = {FileFormat.PDF, FileFormat.DOCX}
_VERSION = "0.1.0"


def _build_market_context(market_profile: str) -> MarketContext:
    profile_id = market_profile.strip().lower() or "uk"
    if profile_id == "uk":
        return MarketContext(profile=MarketProfile.uk_default())
    return MarketContext(
        profile=MarketProfile(profile_id=profile_id, name=profile_id.upper())
    )


def _error_response(
    request: Request,
    status_code: int,
    *,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "details": details or {},
            },
            "request_id": request_id,
        },
    )


def _require_job(job_id: str) -> ValidationJob:
    job = job_manager.get_job(job_id)
    if job is None:
        raise JobNotFoundError(f"Job {job_id} was not found")
    return job


def _validate_upload(file: UploadFile, content: bytes) -> None:
    filename = file.filename or ""
    extension = Path(filename).suffix.lower()

    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "empty_file", "message": "Uploaded file is empty."},
        )
    if len(content) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail={
                "code": "file_too_large",
                "message": "Uploaded file exceeds the 5MB limit.",
                "details": {
                    "size_bytes": len(content),
                    "max_size_bytes": MAX_FILE_SIZE_BYTES,
                },
            },
        )
    if extension not in _ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail={
                "code": "unsupported_extension",
                "message": "Only PDF and DOCX uploads are supported.",
                "details": {"filename": filename},
            },
        )

    detected = detect_file_format(content, filename, content_type=file.content_type)
    if detected.format not in _SUPPORTED_FORMATS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail={
                "code": "unsupported_media_type",
                "message": "The uploaded file is not a valid PDF or DOCX document.",
                "details": {
                    "filename": filename,
                    "content_type": file.content_type or "application/octet-stream",
                    "detected_mime_type": detected.mime_type,
                },
            },
        )

    if detected.format is FileFormat.DOCX:
        safety_issues = check_docx_safety(content)
        if safety_issues:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "unsafe_document",
                    "message": "The uploaded document failed safety checks.",
                    "details": {"issues": safety_issues},
                },
            )


@app.middleware("http")
async def request_context_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    request_id = request.headers.get("x-request-id", str(uuid4()))
    request.state.request_id = request_id
    start = perf_counter()
    logger.info(
        "request.started method=%s path=%s request_id=%s",
        request.method,
        request.url.path,
        request_id,
    )
    response = await call_next(request)
    duration_ms = int((perf_counter() - start) * 1000)
    response.headers["X-Request-ID"] = request_id
    logger.info(
        "request.completed method=%s path=%s status=%s duration_ms=%s request_id=%s",
        request.method,
        request.url.path,
        response.status_code,
        duration_ms,
        request_id,
    )
    return response


@app.exception_handler(ATSCheckerError)
async def handle_ats_checker_error(request: Request, exc: ATSCheckerError) -> JSONResponse:
    if isinstance(exc, JobNotFoundError):
        status_code = status.HTTP_404_NOT_FOUND
    elif isinstance(exc, (FileValidationError, ParsingError)):
        status_code = status.HTTP_400_BAD_REQUEST
    elif type(exc) is ATSCheckerError:
        status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    else:
        status_code = status.HTTP_400_BAD_REQUEST
    return _error_response(
        request,
        status_code,
        code=exc.__class__.__name__,
        message=exc.message,
        details=exc.details,
    )


@app.exception_handler(HTTPException)
async def handle_http_exception(request: Request, exc: HTTPException) -> JSONResponse:
    if isinstance(exc.detail, dict):
        code = str(exc.detail.get("code", "http_error"))
        message = str(exc.detail.get("message", "Request failed"))
        details = exc.detail.get("details")
    else:
        code = "http_error"
        message = str(exc.detail)
        details = None
    return _error_response(
        request,
        exc.status_code,
        code=code,
        message=message,
        details=details if isinstance(details, dict) else None,
    )


@app.exception_handler(RequestValidationError)
async def handle_validation_error(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    return _error_response(
        request,
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        code="request_validation_error",
        message="Request validation failed.",
        details={"errors": exc.errors()},
    )


@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.exception(
        "request.unhandled request_id=%s", getattr(request.state, "request_id", None)
    )
    return _error_response(
        request,
        status.HTTP_500_INTERNAL_SERVER_ERROR,
        code="internal_error",
        message="Internal error",
    )


@app.get("/api/v1/health")
async def health() -> dict[str, str]:
    return {"status": "healthy", "version": _VERSION}


@app.get("/api/v1/health/ready")
async def ready() -> dict[str, object]:
    issues: list[str] = []
    for component in (
        FileTriageStage,
        LayoutAnalysisStage,
        EntityExtractionStage,
        JDMatchingStage,
        ScoringStage,
    ):
        try:
            component()
        except Exception as exc:  # pragma: no cover - defensive readiness reporting
            issues.append(f"{component.__name__}: {exc}")
    if issues:
        return {"status": "degraded", "issues": issues}
    return {"status": "ready"}


@app.post("/api/v1/cv/validate", status_code=status.HTTP_200_OK)
async def validate_cv(
    file: UploadFile = File(...),
    jd_text: str | None = Form(default=None),
    market_profile: str = Form(default="uk"),
) -> dict[str, object]:
    # Stream-read with early termination to prevent OOM from huge uploads
    chunks: list[bytes] = []
    total = 0
    while chunk := await file.read(64 * 1024):
        total += len(chunk)
        if total > MAX_FILE_SIZE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail={
                    "code": "file_too_large",
                    "message": "Uploaded file exceeds the 5MB limit.",
                    "details": {"max_size_bytes": MAX_FILE_SIZE_BYTES},
                },
            )
        chunks.append(chunk)
    content = b"".join(chunks)
    _validate_upload(file, content)

    if jd_text is not None and len(jd_text) > 50_000:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "jd_text_too_large",
                "message": "Job description text exceeds the 50,000 character limit.",
                "details": {"length": len(jd_text), "max_length": 50_000},
            },
        )

    filename = file.filename or "upload.pdf"
    file_input = FileInput(
        content=content,
        filename=filename,
        content_type=file.content_type or "application/octet-stream",
        market_context=_build_market_context(market_profile),
    )
    job = job_manager.create_job(file_input)
    result = await asyncio.to_thread(
        orchestrator.run,
        job.job_id,
        content,
        filename,
        jd_text,
        market_profile,
        content_type=file.content_type or "application/octet-stream",
    )
    completed_job = _require_job(str(job.job_id))
    return {
        "job_id": str(completed_job.job_id),
        "status": completed_job.status.value,
        "result": result.model_dump(mode="json"),
    }


@app.get("/api/v1/jobs/{job_id}")
async def get_job(job_id: str) -> ValidationJob:
    return _require_job(job_id)


@app.delete("/api/v1/jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_job(job_id: str) -> Response:
    deleted = job_manager.delete_job(job_id)
    if not deleted:
        raise JobNotFoundError(f"Job {job_id} was not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def main() -> None:
    uvicorn.run(
        "ats_checker.api.app:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=False,
    )


if __name__ == "__main__":
    main()
