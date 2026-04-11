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
    assert response.json() == {"status": "healthy", "version": "0.1.0"}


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
