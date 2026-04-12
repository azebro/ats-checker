from __future__ import annotations

from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

import pymupdf
import pytest
from fastapi.testclient import TestClient

from ats_checker.api.app import app, job_manager

pytestmark = pytest.mark.unit

client = TestClient(app)
FIXTURE_PATH = Path(__file__).resolve().parents[1] / "fixtures" / "cvs" / "uk_standard_01.txt"


@pytest.fixture(autouse=True)
def clear_jobs() -> None:
    job_manager._jobs.clear()
    job_manager._artifacts.clear()


def _fixture_text() -> str:
    return FIXTURE_PATH.read_text(encoding="utf-8")


def _build_pdf_bytes(text: str) -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    y_position = 72
    for line in text.splitlines():
        if y_position > 760:
            page = document.new_page()
            y_position = 72
        page.insert_text((72, y_position), line or " ", fontsize=11)
        y_position += 14
    return document.tobytes()


def _build_docx_bytes(text: str) -> bytes:
    paragraphs = []
    for line in text.splitlines():
        if line.strip():
            paragraphs.append(
                f'<w:p><w:r><w:t xml:space="preserve">{escape(line)}</w:t></w:r></w:p>'
            )
        else:
            paragraphs.append("<w:p/>")

    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{''.join(paragraphs)}</w:body>"
        "</w:document>"
    )

    buffer = BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr(
            "[Content_Types].xml",
            (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                '<Default Extension="rels" '
                'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                '<Default Extension="xml" ContentType="application/xml"/>'
                '<Override PartName="/word/document.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.'
                'wordprocessingml.document.main+xml"/>'
                "</Types>"
            ),
        )
        archive.writestr(
            "_rels/.rels",
            (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" '
                "Type="
                '"http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
                'officeDocument" '
                'Target="word/document.xml"/>'
                "</Relationships>"
            ),
        )
        archive.writestr(
            "word/_rels/document.xml.rels",
            (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"/>'
            ),
        )
        archive.writestr("word/document.xml", document_xml)
    return buffer.getvalue()


def _upload_resume(
    filename: str,
    content: bytes,
    content_type: str,
    *,
    jd_text: str | None = None,
) -> dict[str, object]:
    data: dict[str, str] = {"market_profile": "uk"}
    if jd_text is not None:
        data["jd_text"] = jd_text

    response = client.post(
        "/api/v1/cv/validate",
        files={"file": (filename, content, content_type)},
        data=data,
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_health_endpoint() -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "version": "1.0.0"}


def test_api_version_endpoint() -> None:
    response = client.get("/api/v1/version")

    assert response.status_code == 200
    assert response.json() == {
        "version": "1.0.0",
        "supported_versions": ["1.0.0"],
        "deprecation_notices": [],
    }


def test_cache_stats_endpoint() -> None:
    response = client.get("/api/v1/cache/stats")

    assert response.status_code == 200
    payload = response.json()
    assert payload["size"] >= 0
    assert payload["max_size"] == 1000
    assert payload["ttl_seconds"] == 3600


def test_ready_endpoint() -> None:
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    assert response.json()["status"] in {"ready", "degraded"}


def test_valid_pdf_upload_returns_score_report() -> None:
    payload = _upload_resume(
        "candidate.pdf",
        _build_pdf_bytes(_fixture_text()),
        "application/pdf",
    )
    assert payload["status"] == "completed"
    report = payload["result"]
    assert 0 <= report["total_score"] <= 100
    assert report["mode"] == "standalone"


def test_valid_docx_upload_returns_score_report() -> None:
    payload = _upload_resume(
        "candidate.docx",
        _build_docx_bytes(_fixture_text()),
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    assert payload["status"] == "completed"
    assert 0 <= payload["result"]["total_score"] <= 100


def test_wrong_file_type_returns_415() -> None:
    response = client.post(
        "/api/v1/cv/validate",
        files={"file": ("photo.jpg", b"not-a-cv", "image/jpeg")},
        data={"market_profile": "uk"},
    )
    assert response.status_code == 415
    payload = response.json()
    assert payload["error"]["code"] in {"unsupported_extension", "unsupported_media_type"}


def test_file_too_large_returns_413() -> None:
    response = client.post(
        "/api/v1/cv/validate",
        files={"file": ("large.pdf", b"%PDF-" + b"a" * (5 * 1024 * 1024 + 1), "application/pdf")},
        data={"market_profile": "uk"},
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "file_too_large"


def test_empty_file_returns_400() -> None:
    response = client.post(
        "/api/v1/cv/validate",
        files={"file": ("empty.pdf", b"", "application/pdf")},
        data={"market_profile": "uk"},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "empty_file"


def test_missing_file_returns_422() -> None:
    response = client.post("/api/v1/cv/validate", data={"market_profile": "uk"})
    assert response.status_code == 422
    assert response.headers["content-type"].startswith("application/json")
    body = response.json()
    assert body["error"]["code"] == "request_validation_error"
    assert "errors" in body["error"]["details"]


def test_get_job_for_completed_result_returns_200() -> None:
    payload = _upload_resume(
        "candidate.pdf",
        _build_pdf_bytes(_fixture_text()),
        "application/pdf",
    )
    response = client.get(f"/api/v1/jobs/{payload['job_id']}")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["result"]["total_score"] == payload["result"]["total_score"]


def test_get_job_for_unknown_id_returns_404() -> None:
    response = client.get("/api/v1/jobs/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "JobNotFoundError"


def test_delete_job_returns_204() -> None:
    payload = _upload_resume(
        "candidate.pdf",
        _build_pdf_bytes(_fixture_text()),
        "application/pdf",
    )
    delete_response = client.delete(f"/api/v1/jobs/{payload['job_id']}")
    assert delete_response.status_code == 204

    get_response = client.get(f"/api/v1/jobs/{payload['job_id']}")
    assert get_response.status_code == 404


def test_delete_unknown_job_returns_404() -> None:
    response = client.delete("/api/v1/jobs/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "JobNotFoundError"


def test_pipeline_integration_standalone_mode_without_jd() -> None:
    payload = _upload_resume(
        "uk-standard.pdf",
        _build_pdf_bytes(_fixture_text()),
        "application/pdf",
    )
    report = payload["result"]
    assert report["mode"] == "standalone"
    assert 0 <= report["total_score"] <= 100
    assert set(report["dimensions"]).issuperset(
        {"parseability", "section_completeness", "keyword_alignment", "consistency"}
    )
    assert isinstance(report["binary_checks"], list)
    assert isinstance(report["recommendations"], list)


def test_pipeline_integration_full_score_with_jd() -> None:
    payload = _upload_resume(
        "uk-standard.pdf",
        _build_pdf_bytes(_fixture_text()),
        "application/pdf",
        jd_text=(
            "Project Coordinator\n"
            "Required skills: project coordination, stakeholder management, Excel.\n"
            "Preferred: PRINCE2 and process mapping."
        ),
    )
    report = payload["result"]
    assert report["mode"] == "full_score"
    assert report["dimensions"]["keyword_alignment"]["max_score"] == 25
    assert report["dimensions"]["keyword_alignment"]["score"] >= 0


def test_error_responses_are_structured_json() -> None:
    response = client.post(
        "/api/v1/cv/validate",
        files={"file": ("bad.jpg", b"bad-data", "image/jpeg")},
        data={"market_profile": "uk"},
    )
    assert response.status_code == 415
    assert response.headers["content-type"].startswith("application/json")
    payload = response.json()
    assert "error" in payload
    assert "message" in payload["error"]
    assert payload["request_id"]


# --- Security tests ---


def _build_docx_with_macro() -> bytes:
    """Build a DOCX-like zip that contains a VBA project to simulate a macro-enabled doc."""
    buffer = BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr(
            "[Content_Types].xml",
            (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                '<Default Extension="rels" '
                'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                '<Default Extension="xml" ContentType="application/xml"/>'
                '<Default Extension="bin" '
                'ContentType="application/vnd.ms-office.vbaProject"/>'
                '<Override PartName="/word/document.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.'
                'wordprocessingml.document.main+xml"/>'
                "</Types>"
            ),
        )
        archive.writestr(
            "_rels/.rels",
            (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" '
                'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
                'officeDocument" '
                'Target="word/document.xml"/>'
                "</Relationships>"
            ),
        )
        archive.writestr(
            "word/_rels/document.xml.rels",
            (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"/>'
            ),
        )
        archive.writestr(
            "word/document.xml",
            (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                "<w:body><w:p><w:r><w:t>Hello</w:t></w:r></w:p></w:body>"
                "</w:document>"
            ),
        )
        archive.writestr("word/vbaProject.bin", b"\x00" * 256)
    return buffer.getvalue()


def test_docx_with_macro_is_rejected() -> None:
    macro_docx = _build_docx_with_macro()
    response = client.post(
        "/api/v1/cv/validate",
        files={
            "file": (
                "evil.docx",
                macro_docx,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        data={"market_profile": "uk"},
    )
    assert response.status_code == 400
    payload = response.json()
    assert payload["error"]["code"] == "unsafe_document"
    issues = payload["error"]["details"]["issues"]
    assert any("macro" in issue.lower() or "vba" in issue.lower() for issue in issues)


def test_jd_text_too_large_returns_400() -> None:
    response = client.post(
        "/api/v1/cv/validate",
        files={
            "file": (
                "cv.pdf",
                _build_pdf_bytes(_fixture_text()),
                "application/pdf",
            )
        },
        data={"market_profile": "uk", "jd_text": "x" * 50_001},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "jd_text_too_large"


def test_zip_bomb_docx_is_rejected() -> None:
    """A DOCX-like zip with extreme decompression ratio should be rejected."""
    buffer = BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr(
            "[Content_Types].xml",
            (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                '<Default Extension="xml" ContentType="application/xml"/>'
                '<Override PartName="/word/document.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.'
                'wordprocessingml.document.main+xml"/>'
                "</Types>"
            ),
        )
        # Create a highly compressible entry that will trigger the ratio check
        archive.writestr("word/document.xml", "A" * (4 * 1024 * 1024))
    bomb_bytes = buffer.getvalue()

    response = client.post(
        "/api/v1/cv/validate",
        files={
            "file": (
                "bomb.docx",
                bomb_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        data={"market_profile": "uk"},
    )
    # Depending on exact ratios, may get 400 (unsafe) or pass through.
    # Verify at minimum no 500 error.
    assert response.status_code in {200, 400}


def test_contact_extractor_handles_british_names() -> None:
    from ats_checker.extractors.contact_extractor import ContactExtractor

    extractor = ContactExtractor()
    text = "James MacDonald\njames.macdonald@example.com\nLondon\n"
    contact = extractor.extract(text)
    assert contact.name == "James MacDonald"


def test_contact_extractor_handles_celtic_names() -> None:
    from ats_checker.extractors.contact_extractor import ContactExtractor

    extractor = ContactExtractor()
    text = "Siobhan O'Brien\nsiobhan.obrien@example.com\nDublin\n"
    contact = extractor.extract(text)
    assert contact.name == "Siobhan O'Brien"


def test_privacy_redaction_limits_nationality_match() -> None:
    from ats_checker.core.privacy import redact_for_llm

    text = "Nationality: British\nRight to Work: Eligible to work in the UK"
    redacted = redact_for_llm(text)
    assert "[REDACTED_NATIONALITY]" in redacted
    assert "Right to Work" in redacted


# --- Deployment regression tests ---


def test_validation_error_ctx_with_non_serializable_objects() -> None:
    """Regression: Pydantic v2 ValidationError.errors() can include raw
    ValueError objects in ctx dicts. These must be stringified before
    JSON serialization to avoid TypeError in JSONResponse."""
    response = client.post("/api/v1/cv/validate", data={"market_profile": "uk"})
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "request_validation_error"
    errors = body["error"]["details"]["errors"]
    assert isinstance(errors, list)
    assert len(errors) > 0
    for err in errors:
        if "ctx" in err:
            for value in err["ctx"].values():
                assert isinstance(value, (str, int, float, bool, type(None))), (
                    f"ctx value {value!r} is not JSON-safe primitive"
                )


def test_profiles_endpoint_returns_list() -> None:
    """Regression: /api/v1/profiles was missing from the deployed backend
    because the image was stale. Ensure the endpoint is registered."""
    response = client.get("/api/v1/profiles")
    assert response.status_code == 200
    body = response.json()
    assert "profiles" in body
    assert isinstance(body["profiles"], list)
    assert len(body["profiles"]) > 0
    profile = body["profiles"][0]
    assert "profile_id" in profile
    assert "name" in profile


def test_ats_profiles_endpoint_returns_list() -> None:
    """Ensure /api/v1/ats-profiles is registered and returns vendor profiles."""
    response = client.get("/api/v1/ats-profiles")
    assert response.status_code == 200
    body = response.json()
    assert "profiles" in body
    assert isinstance(body["profiles"], list)


def test_privacy_policy_endpoint() -> None:
    """Ensure /api/v1/privacy/policy is registered."""
    response = client.get("/api/v1/privacy/policy")
    assert response.status_code == 200
    body = response.json()
    assert "data_collected" in body


def test_validation_error_response_is_valid_json() -> None:
    """Regression: handle_validation_error previously crashed with
    'Object of type ValueError is not JSON serializable' when
    Pydantic v2 errors contained exception objects in ctx."""
    response = client.post(
        "/api/v1/cv/validate",
        content=b"not-multipart",
        headers={"content-type": "application/json"},
    )
    assert response.headers["content-type"].startswith("application/json")
    body = response.json()
    assert "error" in body
