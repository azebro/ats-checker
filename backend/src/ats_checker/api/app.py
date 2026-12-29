from __future__ import annotations

import asyncio
import hashlib
import logging
import secrets
import sys
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from time import perf_counter
from typing import Any
from uuid import UUID, uuid4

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

from ats_checker.api.middleware import RateLimitMiddleware, RequestTimingMiddleware
from ats_checker.api.versioning import API_VERSION, get_api_info
from ats_checker.core.audit import AuditLogger
from ats_checker.core.cache import default_llm_response_cache
from ats_checker.core.config import get_settings
from ats_checker.core.data_manager import DataManager
from ats_checker.core.errors import (
    ATSCheckerError,
    FileValidationError,
    JobNotFoundError,
    ParsingError,
)
from ats_checker.core.market_profiles import MarketProfileRegistry
from ats_checker.core.models import (
    FileFormat,
    FileInput,
    MarketContext,
    ValidationJob,
)
from ats_checker.parsers.base import check_docx_safety, detect_file_format
from ats_checker.persistence.sql_job_manager import SQLJobManager
from ats_checker.pipeline.jobs import JobManager
from ats_checker.pipeline.orchestrator import PipelineOrchestrator
from ats_checker.pipeline.stage1_triage import MAX_FILE_SIZE_BYTES, FileTriageStage
from ats_checker.pipeline.stage2_layout import LayoutAnalysisStage
from ats_checker.pipeline.stage3_extraction import EntityExtractionStage
from ats_checker.pipeline.stage4_matching import JDMatchingStage
from ats_checker.pipeline.stage5_scoring import ScoringStage

settings = get_settings()

# ── Azure Monitor / Application Insights ─────────────────────────────
# Must be configured BEFORE logging.basicConfig so the SDK attaches its
# handlers to the root logger and exports logs, traces, and metrics.
if settings.app_insights_connection_string:
    try:
        from azure.monitor.opentelemetry import configure_azure_monitor

        configure_azure_monitor(
            connection_string=settings.app_insights_connection_string,
            enable_live_metrics=True,
        )
        _ai_enabled = True
    except Exception as _ai_err:  # noqa: BLE001
        _ai_enabled = False
        import sys as _sys

        print(
            f"ERROR: Failed to configure Azure Monitor: {_ai_err}",
            file=_sys.stderr,
        )
else:
    _ai_enabled = False

_log_level = getattr(logging, settings.log_level.upper(), logging.INFO)
logging.basicConfig(
    level=_log_level,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
    stream=sys.stderr,
    force=True,
)
logger = logging.getLogger("ats_checker.api")

if settings.app_insights_connection_string:
    if _ai_enabled:
        logger.info("Application Insights telemetry ENABLED")
    else:
        logger.error(
            "Application Insights connection string is set but SDK "
            "failed to initialise — telemetry is NOT being exported"
        )
else:
    logger.info("Application Insights not configured (no connection string)")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    stop = asyncio.Event()

    async def cleanup() -> None:
        while not stop.is_set():
            try:
                await asyncio.to_thread(data_manager.purge_expired)
            except Exception:
                logger.exception("Job retention cleanup failed; will retry")
            try:
                await asyncio.wait_for(stop.wait(), timeout=60)
            except TimeoutError:
                pass

    task = asyncio.create_task(cleanup())
    try:
        yield
    finally:
        stop.set()
        await task


app = FastAPI(title=settings.app_name, version=API_VERSION, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.is_development else settings.allowed_origins,
    allow_credentials=not settings.is_development,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RequestTimingMiddleware)
app.add_middleware(RateLimitMiddleware, requests_per_minute=600, burst_limit=50)


def _create_job_manager() -> JobManager:
    if settings.sql_server_fqdn:
        try:
            from sqlalchemy import text

            mgr = SQLJobManager()
            with mgr._engine.connect() as conn:
                conn.execute(text("SELECT 1"))
        except Exception:
            logger.error(
                "DEGRADED: SQL connection to %s/%s FAILED — falling back to "
                "in-memory job manager. Jobs will NOT survive restarts. "
                "Fix: grant managed identity access to the SQL database "
                "and ensure firewall allows Container Apps subnet.",
                settings.sql_server_fqdn,
                settings.sql_database_name,
                exc_info=True,
            )
        else:
            from sqlalchemy import select
            from sqlalchemy.exc import SQLAlchemyError

            from ats_checker.persistence.tables import validation_jobs

            try:
                with mgr._engine.connect() as conn:
                    conn.execute(select(validation_jobs.c.access_token_hash).limit(0))
            except SQLAlchemyError as exc:
                raise RuntimeError(
                    "Could not verify the SQL job-token schema. Check the connection and run "
                    "`alembic upgrade head` before starting the API."
                ) from exc
            logger.info("Using Azure SQL-backed job manager")
            return mgr

    logger.info("Using in-memory job manager")
    return JobManager()


job_manager = _create_job_manager()
audit_logger = AuditLogger()
data_manager = DataManager(job_manager, audit_logger)
orchestrator = PipelineOrchestrator(job_manager, audit_logger=audit_logger)
llm_response_cache = default_llm_response_cache


async def _run_new_job[T](job_id: UUID, operation: Callable[[], T]) -> T:
    try:
        return await asyncio.to_thread(operation)
    except Exception:
        try:
            await asyncio.to_thread(data_manager.delete_user_data, job_id)
        except JobNotFoundError:
            pass
        except Exception:
            logger.exception("Failed to clean up inaccessible job %s", job_id)
        raise


_ALLOWED_EXTENSIONS = {".pdf", ".docx"}
_SUPPORTED_FORMATS = {FileFormat.PDF, FileFormat.DOCX}


def _build_market_context(market_profile: str) -> MarketContext:
    profile_id = market_profile.strip().lower() or "uk"
    try:
        return MarketContext(profile=MarketProfileRegistry.get(profile_id))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "invalid_market_profile",
                "message": str(exc),
                "details": {"market_profile": profile_id},
            },
        ) from exc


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


def _require_job_access(request: Request, job_id: UUID | str) -> None:
    scheme, separator, token = request.headers.get("authorization", "").partition(" ")
    if (
        scheme.lower() != "bearer"
        or not separator
        or not token
        or not job_manager.check_job_access(job_id, token)
    ):
        raise JobNotFoundError(f"Job {job_id} was not found")


def _new_job_token() -> tuple[str, str]:
    token = secrets.token_urlsafe(32)
    return token, hashlib.sha256(token.encode("utf-8")).hexdigest()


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
    response.headers["Cache-Control"] = "no-store"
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
async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    safe_errors = []
    for err in exc.errors():
        clean = {k: v for k, v in err.items() if k != "ctx"}
        if "ctx" in err:
            clean["ctx"] = {
                k: str(v) if not isinstance(v, (str, int, float, bool, type(None))) else v
                for k, v in err["ctx"].items()
            }
        safe_errors.append(clean)
    return _error_response(
        request,
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        code="request_validation_error",
        message="Request validation failed.",
        details={"errors": safe_errors},
    )


@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("request.unhandled request_id=%s", getattr(request.state, "request_id", None))
    return _error_response(
        request,
        status.HTTP_500_INTERNAL_SERVER_ERROR,
        code="internal_error",
        message="Internal error",
    )


@app.get("/api/v1/health")
async def health() -> dict[str, str]:
    return {"status": "healthy", "version": API_VERSION}


@app.get("/api/v1/version")
async def api_version() -> dict[str, object]:
    """Return API version information."""
    return get_api_info()


@app.get("/api/v1/cache/stats")
async def cache_stats() -> dict[str, object]:
    """Return LLM cache statistics."""
    return {"enabled": False, **llm_response_cache.stats()}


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


@app.get("/api/v1/profiles")
async def list_market_profiles() -> dict[str, object]:
    profiles = [
        profile.model_dump(mode="json") for profile in MarketProfileRegistry.list_profiles()
    ]
    return {"profiles": profiles}


@app.get("/api/v1/ats-profiles")
async def list_ats_profiles() -> dict[str, object]:
    """List available ATS vendor profiles."""
    from ats_checker.scoring.ats_profiles import ATSProfileRegistry

    registry = ATSProfileRegistry()
    return {
        "profiles": [
            {
                "vendor_id": p.vendor_id,
                "vendor_name": p.vendor_name,
                "description": p.description,
                "regions": p.regions,
            }
            for p in registry.list_profiles()
        ]
    }


@app.post("/api/v1/cv/simulate-ats", status_code=status.HTTP_200_OK)
async def simulate_ats(
    request: Request,
    file: UploadFile = File(...),
    jd_text: str | None = Form(default=None),
    market_profile: str = Form(default="uk"),
    vendors: str | None = Form(default=None),
) -> dict[str, object]:
    form = await request.form()
    market_profile_explicit = "market_profile" in form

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
    access_token, token_hash = _new_job_token()
    job = job_manager.create_job(file_input, access_token_hash=token_hash)

    vendor_ids = [v.strip() for v in vendors.split(",")] if vendors else None

    result = await _run_new_job(
        job.job_id,
        lambda: orchestrator.simulate(
            job.job_id,
            content,
            filename,
            jd_text,
            market_profile,
            vendor_ids,
            market_profile_explicit=market_profile_explicit,
            content_type=file.content_type or "application/octet-stream",
        ),
    )
    completed_job = _require_job(str(job.job_id))
    return {
        "job_id": str(completed_job.job_id),
        "access_token": access_token,
        "status": completed_job.status.value,
        "result": {
            "vendor_results": [
                {
                    "vendor_id": r.vendor_id,
                    "vendor_name": r.vendor_name,
                    "adjusted_score": r.adjusted_score,
                    "interpretation": r.interpretation,
                    "key_issues": r.key_issues,
                    "recommendations": r.recommendations,
                }
                for r in result.vendor_results
            ],
            "best_score": {
                "vendor_id": result.best_score.vendor_id,
                "adjusted_score": result.best_score.adjusted_score,
            }
            if result.best_score
            else None,
            "worst_score": {
                "vendor_id": result.worst_score.vendor_id,
                "adjusted_score": result.worst_score.adjusted_score,
            }
            if result.worst_score
            else None,
            "average_score": result.average_score,
            "universal_issues": result.universal_issues,
            "summary": result.summary,
        },
    }


@app.post("/api/v1/cover-letter/validate", status_code=status.HTTP_200_OK)
async def validate_cover_letter(
    file: UploadFile = File(...),
    jd_text: str = Form(default=""),
    job_id: str = Form(default=""),
) -> dict[str, object]:
    """Validate a cover letter for ATS compatibility."""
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

    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "empty_file", "message": "Uploaded file is empty."},
        )

    cl_text: str
    filename = file.filename or "cover-letter"
    content_type = file.content_type or "application/octet-stream"
    detected = detect_file_format(content, filename, content_type=content_type)
    if detected.format in {FileFormat.PDF, FileFormat.DOCX}:
        cl_input = FileInput(
            content=content,
            filename=filename,
            content_type=content_type,
            market_context=MarketContext(),
        )
        parse_result = FileTriageStage().run(cl_input)
        cl_text = parse_result.reading_order_text or parse_result.raw_text
    else:
        cl_text = content.decode("utf-8", errors="replace")

    from ats_checker.scoring.cover_letter import CoverLetterValidator

    validator = CoverLetterValidator()

    parsed_jd = None
    if jd_text.strip():
        from ats_checker.matchers.jd_parser import BasicJDParser

        parsed_jd = BasicJDParser().parse(jd_text)

    candidate = None
    if job_id.strip():
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail={
                "code": "candidate_context_unavailable",
                "message": (
                    "Cover-letter consistency checks require persisted candidate "
                    "extraction data, which is not currently stored with validation jobs."
                ),
            },
        )

    result = validator.validate(cl_text, candidate=candidate, parsed_jd=parsed_jd)
    return {
        "parseability": result.parseability,
        "content_relevance": result.content_relevance,
        "structure": result.structure,
        "consistency": result.consistency,
        "total": result.total,
        "binary_checks": [
            {"name": c.name, "passed": c.passed, "message": c.message} for c in result.binary_checks
        ],
        "recommendations": result.recommendations,
    }


@app.post("/api/v1/cv/validate", status_code=status.HTTP_200_OK)
async def validate_cv(
    request: Request,
    file: UploadFile = File(...),
    jd_text: str | None = Form(default=None),
    market_profile: str = Form(default="uk"),
) -> dict[str, object]:
    form = await request.form()
    market_profile_explicit = "market_profile" in form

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
    access_token, token_hash = _new_job_token()
    job = job_manager.create_job(file_input, access_token_hash=token_hash)
    result = await _run_new_job(
        job.job_id,
        lambda: orchestrator.run(
            job.job_id,
            content,
            filename,
            jd_text,
            market_profile,
            market_profile_explicit=market_profile_explicit,
            content_type=file.content_type or "application/octet-stream",
        ),
    )
    completed_job = _require_job(str(job.job_id))
    return {
        "job_id": str(completed_job.job_id),
        "access_token": access_token,
        "status": completed_job.status.value,
        "result": result.model_dump(mode="json"),
    }


@app.get("/api/v1/jobs/{job_id}")
async def get_job(job_id: str, request: Request) -> ValidationJob:
    _require_job_access(request, job_id)
    return _require_job(job_id)


@app.delete("/api/v1/jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_job(job_id: str, request: Request) -> Response:
    _require_job_access(request, job_id)
    try:
        uid = UUID(job_id)
    except ValueError as exc:
        raise JobNotFoundError(f"Job {job_id} was not found") from exc
    data_manager.delete_user_data(uid)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- GDPR Data Subject Endpoints ---


@app.get("/api/v1/user/data/{job_id}")
async def export_user_data(job_id: UUID, request: Request) -> dict[str, object]:
    """Export available job metadata, results and local audit events."""
    _require_job_access(request, job_id)
    return data_manager.export_user_data(job_id)


@app.delete("/api/v1/user/data/{job_id}")
async def delete_user_data(job_id: UUID, request: Request) -> dict[str, object]:
    """Delete the job record, artifact records and local audit events."""
    _require_job_access(request, job_id)
    return data_manager.delete_user_data(job_id)


@app.get("/api/v1/user/data/{job_id}/retention")
async def get_retention_info(job_id: UUID, request: Request) -> dict[str, object]:
    """Get retention schedule for a validation job."""
    _require_job_access(request, job_id)
    return data_manager.get_retention_info(job_id)


@app.get("/api/v1/privacy/policy")
async def get_privacy_policy() -> dict[str, object]:
    """Return data processing summary for transparency."""
    return {
        "data_collected": [
            "uploaded CV file (PDF/DOCX)",
            "optional job description text",
            "selected market profile",
        ],
        "processing_purposes": [
            "ATS compatibility validation",
            "keyword alignment scoring",
            "formatting and structure analysis",
        ],
        "retention_period": (
            "Job records and this process's audit events are eligible for deletion "
            "24 hours after creation; cleanup runs at startup and approximately every minute."
        ),
        "retention_limitations": (
            "Cleanup requires a running API and does not delete external caches, backups, logs, "
            "provider data or blobs. Audit events in other API processes are cleaned on their "
            "next cleanup pass. In-flight processing is not cancelled by deletion."
        ),
        "third_party_processors": [
            {
                "name": "Cloud LLM provider",
                "purpose": "entity extraction and structured analysis",
                "data_sent": "pattern-redacted CV text and, where used, job description text",
            }
        ],
        "data_subject_rights": [
            "Right to access (GET /api/v1/user/data/{job_id})",
            "Right to erasure (DELETE /api/v1/user/data/{job_id})",
            "Right to data portability (GET /api/v1/user/data/{job_id})",
            "Right to information (GET /api/v1/privacy/policy)",
        ],
        "automated_decision_making": (
            "Scoring is fully automated but advisory only. "
            "No employment decisions are made by this system."
        ),
        "pii_handling": (
            "CV redaction is pattern-based and may miss personal data; "
            "job descriptions may be sent without that redaction."
        ),
    }


def main() -> None:
    uvicorn.run(
        "ats_checker.api.app:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=False,
    )


if __name__ == "__main__":
    main()
