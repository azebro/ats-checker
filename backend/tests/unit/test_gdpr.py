from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from ats_checker.core.audit import AuditLogger
from ats_checker.core.data_manager import DataManager
from ats_checker.core.models import (
    AuditEvent,
    JobStatus,
    MarketProfile,
    ScoreReport,
    ValidationJob,
)
from ats_checker.core.privacy import RedactionReport, redact_for_llm, redact_for_llm_with_report
from ats_checker.pipeline.jobs import JobManager


# ---------------------------------------------------------------------------
# Redaction tests
# ---------------------------------------------------------------------------

class TestRedactionPipeline:
    """Full coverage of the PII redaction pipeline."""

    @pytest.mark.unit
    def test_dob_redaction(self) -> None:
        text = "Date of Birth: 15/03/1990\nSome other content"
        result = redact_for_llm(text)
        assert "[REDACTED_DOB]" in result
        assert "15/03/1990" not in result

    @pytest.mark.unit
    def test_dob_variants(self) -> None:
        for line in [
            "DOB: 1990-03-15",
            "Born: 15 March 1990",
            "Date of birth: March 15, 1990",
        ]:
            result = redact_for_llm(line)
            assert "[REDACTED_DOB]" in result, f"Failed for: {line}"

    @pytest.mark.unit
    def test_nationality_redaction(self) -> None:
        text = "Nationality: British"
        result = redact_for_llm(text)
        assert "[REDACTED_NATIONALITY]" in result
        assert "British" not in result

    @pytest.mark.unit
    def test_marital_status_redaction(self) -> None:
        for status_text in ["Marital status: Married", "Single", "Divorced"]:
            result = redact_for_llm(status_text)
            assert "[REDACTED_MARITAL_STATUS]" in result

    @pytest.mark.unit
    def test_photo_reference_redaction(self) -> None:
        text = "See my photograph attached below"
        result = redact_for_llm(text)
        assert "[REDACTED_PHOTO_REFERENCE]" in result

    @pytest.mark.unit
    def test_ni_number_redaction(self) -> None:
        text = "My NI number is AB 12 34 56 C"
        result = redact_for_llm(text)
        assert "[REDACTED_NI_NUMBER]" in result
        assert "AB 12 34 56 C" not in result

    @pytest.mark.unit
    def test_ni_number_no_spaces(self) -> None:
        text = "NI: AB123456C"
        result = redact_for_llm(text)
        assert "[REDACTED_NI_NUMBER]" in result

    @pytest.mark.unit
    def test_passport_redaction(self) -> None:
        text = "Passport No: 123456789"
        result = redact_for_llm(text)
        assert "[REDACTED_PASSPORT]" in result
        assert "123456789" not in result

    @pytest.mark.unit
    def test_driving_licence_redaction(self) -> None:
        text = "Driving Licence No: SMITH 901019 AB1CD"
        result = redact_for_llm(text)
        assert "[REDACTED_DRIVING_LICENCE]" in result

    @pytest.mark.unit
    def test_age_redaction(self) -> None:
        text = "Age: 35"
        result = redact_for_llm(text)
        assert "[REDACTED_AGE]" in result
        assert "35" not in result

    @pytest.mark.unit
    def test_gender_redaction(self) -> None:
        text = "Gender: Male"
        result = redact_for_llm(text)
        assert "[REDACTED_GENDER]" in result
        assert "Male" not in result

    @pytest.mark.unit
    def test_religion_redaction(self) -> None:
        text = "Religion: Christianity"
        result = redact_for_llm(text)
        assert "[REDACTED_RELIGION]" in result
        assert "Christianity" not in result

    @pytest.mark.unit
    def test_disability_redaction(self) -> None:
        text = "Disability: Hearing impairment"
        result = redact_for_llm(text)
        assert "[REDACTED_DISABILITY]" in result

    @pytest.mark.unit
    def test_sexual_orientation_redaction(self) -> None:
        text = "Sexual orientation: Prefer not to say"
        result = redact_for_llm(text)
        assert "[REDACTED_SEXUAL_ORIENTATION]" in result

    @pytest.mark.unit
    def test_id_number_redaction(self) -> None:
        text = "ID Number: ABC-1234-5678"
        result = redact_for_llm(text)
        assert "[REDACTED_ID_NUMBER]" in result

    @pytest.mark.unit
    def test_non_sensitive_text_preserved(self) -> None:
        text = "Senior Software Engineer with 10 years experience in Python"
        result = redact_for_llm(text)
        assert result == text


class TestRedactionReport:
    """Verify the reporting variant tracks counts without leaking PII."""

    @pytest.mark.unit
    def test_report_generation(self) -> None:
        text = (
            "Date of Birth: 15/03/1990\n"
            "Nationality: British\n"
            "Gender: Male\n"
            "Skills: Python, FastAPI\n"
        )
        report = redact_for_llm_with_report(text)
        assert isinstance(report, RedactionReport)
        assert report.total_redactions >= 3
        assert "dob" in report.redaction_types
        assert "nationality" in report.redaction_types
        assert "gender" in report.redaction_types
        assert "15/03/1990" not in report.redacted_text
        assert "British" not in report.redacted_text
        assert "Python" in report.redacted_text

    @pytest.mark.unit
    def test_report_no_redactions(self) -> None:
        text = "Senior Developer at Example Corp"
        report = redact_for_llm_with_report(text)
        assert report.total_redactions == 0
        assert report.redaction_types == {}
        assert report.redacted_text == text

    @pytest.mark.unit
    def test_report_ni_number_counted(self) -> None:
        text = "NI number AB 12 34 56 C is mine"
        report = redact_for_llm_with_report(text)
        assert "ni_number" in report.redaction_types
        assert report.redaction_types["ni_number"] >= 1


# ---------------------------------------------------------------------------
# Audit logger tests
# ---------------------------------------------------------------------------

class TestAuditLogger:
    """Verify audit event creation and filtering."""

    @pytest.mark.unit
    def test_log_data_access(self) -> None:
        logger = AuditLogger()
        job_id = uuid4()
        event = logger.log_data_access(job_id, "user", "viewed results")
        assert event.event_type == "data_access"
        assert event.job_id == job_id
        assert event.actor == "user"
        assert event.details == "viewed results"

    @pytest.mark.unit
    def test_log_data_deletion(self) -> None:
        logger = AuditLogger()
        job_id = uuid4()
        event = logger.log_data_deletion(job_id, "user", "GDPR erasure")
        assert event.event_type == "data_deletion"

    @pytest.mark.unit
    def test_log_data_export(self) -> None:
        logger = AuditLogger()
        job_id = uuid4()
        event = logger.log_data_export(job_id, "user", "data portability")
        assert event.event_type == "data_export"

    @pytest.mark.unit
    def test_log_processing(self) -> None:
        logger = AuditLogger()
        job_id = uuid4()
        event = logger.log_processing(job_id, "system", "LLM call")
        assert event.event_type == "processing"

    @pytest.mark.unit
    def test_log_redaction(self) -> None:
        logger = AuditLogger()
        job_id = uuid4()
        report = RedactionReport(
            total_redactions=3,
            redaction_types={"dob": 1, "ni_number": 2},
            redacted_text="...",
        )
        event = logger.log_redaction(job_id, report)
        assert event.event_type == "redaction"
        assert "dob=1" in event.details
        assert "ni_number=2" in event.details

    @pytest.mark.unit
    def test_get_events_by_job(self) -> None:
        logger = AuditLogger()
        job_a = uuid4()
        job_b = uuid4()
        logger.log_data_access(job_a, "user", "access a")
        logger.log_data_access(job_b, "user", "access b")
        logger.log_processing(job_a, "system", "process a")

        events_a = logger.get_events(job_a)
        assert len(events_a) == 2
        events_b = logger.get_events(job_b)
        assert len(events_b) == 1

    @pytest.mark.unit
    def test_get_events_all(self) -> None:
        logger = AuditLogger()
        job_id = uuid4()
        logger.log_data_access(job_id, "user", "test")
        logger.log_processing(job_id, "system", "test")
        assert len(logger.get_events()) == 2

    @pytest.mark.unit
    def test_get_events_by_type(self) -> None:
        logger = AuditLogger()
        job_id = uuid4()
        logger.log_data_access(job_id, "user", "a")
        logger.log_processing(job_id, "system", "b")
        logger.log_data_access(job_id, "user", "c")

        access_events = logger.get_events_by_type("data_access")
        assert len(access_events) == 2
        processing_events = logger.get_events_by_type("processing")
        assert len(processing_events) == 1

    @pytest.mark.unit
    def test_clear_events_for_job(self) -> None:
        logger = AuditLogger()
        job_a = uuid4()
        job_b = uuid4()
        logger.log_data_access(job_a, "user", "a")
        logger.log_data_access(job_b, "user", "b")
        removed = logger.clear_events_for_job(job_a)
        assert removed == 1
        assert len(logger.get_events(job_a)) == 0
        assert len(logger.get_events(job_b)) == 1


# ---------------------------------------------------------------------------
# Data manager tests
# ---------------------------------------------------------------------------

class TestDataManager:
    """GDPR data subject request handling."""

    def _create_job(self, job_manager: JobManager) -> ValidationJob:
        return job_manager.create_job(
            market_profile=MarketProfile.uk_default(),
            blob_uri="memory://test",
        )

    @pytest.mark.unit
    def test_export_user_data(self) -> None:
        jm = JobManager()
        al = AuditLogger()
        dm = DataManager(jm, al)

        job = self._create_job(jm)
        al.log_data_access(job.job_id, "system", "test event")

        export = dm.export_user_data(job.job_id)
        assert export["job_id"] == str(job.job_id)
        assert "metadata" in export
        assert "result" in export
        assert "audit_trail" in export
        assert len(export["audit_trail"]) >= 1

    @pytest.mark.unit
    def test_export_does_not_include_raw_cv(self) -> None:
        jm = JobManager()
        al = AuditLogger()
        dm = DataManager(jm, al)
        job = self._create_job(jm)

        export = dm.export_user_data(job.job_id)
        export_str = str(export)
        assert "raw_text" not in export_str
        assert "content" not in export_str or "content_type" not in export_str

    @pytest.mark.unit
    def test_export_nonexistent_job(self) -> None:
        jm = JobManager()
        al = AuditLogger()
        dm = DataManager(jm, al)

        with pytest.raises(Exception, match="not found"):
            dm.export_user_data(uuid4())

    @pytest.mark.unit
    def test_delete_user_data(self) -> None:
        jm = JobManager()
        al = AuditLogger()
        dm = DataManager(jm, al)

        job = self._create_job(jm)
        al.log_data_access(job.job_id, "system", "test")
        al.log_processing(job.job_id, "system", "test")

        result = dm.delete_user_data(job.job_id)
        assert result["deleted"] is True
        assert result["items_removed"]["audit_events"] == 2
        assert jm.get_job(job.job_id) is None

    @pytest.mark.unit
    def test_delete_cascade(self) -> None:
        jm = JobManager()
        al = AuditLogger()
        dm = DataManager(jm, al)

        job = self._create_job(jm)
        jm.update_status(
            job.job_id,
            status=JobStatus.COMPLETED,
            result=ScoreReport(total_score=75),
        )
        al.log_data_access(job.job_id, "system", "data")

        result = dm.delete_user_data(job.job_id)
        assert result["deleted"] is True
        assert jm.get_job(job.job_id) is None
        # Deletion tombstone event should exist
        deletion_events = al.get_events_by_type("data_deletion")
        assert len(deletion_events) == 1

    @pytest.mark.unit
    def test_delete_nonexistent_job(self) -> None:
        jm = JobManager()
        al = AuditLogger()
        dm = DataManager(jm, al)

        with pytest.raises(Exception, match="not found"):
            dm.delete_user_data(uuid4())

    @pytest.mark.unit
    def test_retention_info(self) -> None:
        jm = JobManager()
        al = AuditLogger()
        dm = DataManager(jm, al)

        job = self._create_job(jm)
        info = dm.get_retention_info(job.job_id)

        assert info["job_id"] == str(job.job_id)
        assert info["retention_hours"] == 24
        assert "expires_at" in info
        assert "data_types_held" in info
        assert "job_metadata" in info["data_types_held"]

    @pytest.mark.unit
    def test_retention_info_nonexistent_job(self) -> None:
        jm = JobManager()
        al = AuditLogger()
        dm = DataManager(jm, al)

        with pytest.raises(Exception, match="not found"):
            dm.get_retention_info(uuid4())


# ---------------------------------------------------------------------------
# API endpoint tests
# ---------------------------------------------------------------------------

class TestGDPREndpoints:
    """FastAPI endpoint tests for GDPR routes."""

    @pytest.fixture()
    def client(self) -> TestClient:
        from ats_checker.api.app import app
        return TestClient(app)

    @pytest.mark.unit
    def test_privacy_policy_endpoint(self, client: TestClient) -> None:
        resp = client.get("/api/v1/privacy/policy")
        assert resp.status_code == 200
        body = resp.json()
        assert "data_collected" in body
        assert "retention_period" in body
        assert "data_subject_rights" in body
        assert "third_party_processors" in body
        assert "pii_handling" in body

    @pytest.mark.unit
    def test_export_nonexistent_returns_404(self, client: TestClient) -> None:
        fake_id = str(uuid4())
        resp = client.get(f"/api/v1/user/data/{fake_id}")
        assert resp.status_code == 404

    @pytest.mark.unit
    def test_delete_nonexistent_returns_404(self, client: TestClient) -> None:
        fake_id = str(uuid4())
        resp = client.delete(f"/api/v1/user/data/{fake_id}")
        assert resp.status_code == 404

    @pytest.mark.unit
    def test_retention_nonexistent_returns_404(self, client: TestClient) -> None:
        fake_id = str(uuid4())
        resp = client.get(f"/api/v1/user/data/{fake_id}/retention")
        assert resp.status_code == 404
