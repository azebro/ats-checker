from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from ats_checker.worker import (
    PermanentWorkerError,
    _configure_logging,
    _extract_job_id,
    _install_signal_handlers,
    _message_body_to_text,
    _process_message,
    main,
    run_worker,
)

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# _message_body_to_text
# ---------------------------------------------------------------------------


def _make_message(body: object) -> SimpleNamespace:
    return SimpleNamespace(body=body)


def test_message_body_str() -> None:
    assert _message_body_to_text(_make_message("hello")) == "hello"


def test_message_body_bytes() -> None:
    assert _message_body_to_text(_make_message(b"hello")) == "hello"


def test_message_body_bytearray() -> None:
    assert _message_body_to_text(_make_message(bytearray(b"hello"))) == "hello"


def test_message_body_iterable_bytes() -> None:
    result = _message_body_to_text(_make_message([b"hel", b"lo"]))
    assert result == "hello"


def test_message_body_iterable_str_parts() -> None:
    result = _message_body_to_text(_make_message([42, "abc"]))
    assert "42" in result
    assert "abc" in result


def test_message_body_non_iterable() -> None:
    result = _message_body_to_text(_make_message(12345))
    assert result == "12345"


# ---------------------------------------------------------------------------
# _extract_job_id
# ---------------------------------------------------------------------------


def test_extract_job_id_plain_string() -> None:
    assert _extract_job_id("abc-123") == "abc-123"


def test_extract_job_id_json_string() -> None:
    assert _extract_job_id(json.dumps("job-42")) == "job-42"


def test_extract_job_id_json_dict() -> None:
    assert _extract_job_id(json.dumps({"job_id": "id-1"})) == "id-1"


def test_extract_job_id_empty_raises() -> None:
    with pytest.raises(PermanentWorkerError, match="empty"):
        _extract_job_id("   ")


def test_extract_job_id_dict_missing_job_id_raises() -> None:
    with pytest.raises(PermanentWorkerError, match="job_id missing"):
        _extract_job_id(json.dumps({"other": "value"}))


def test_extract_job_id_unsupported_payload_raises() -> None:
    with pytest.raises(PermanentWorkerError, match="unsupported"):
        _extract_job_id(json.dumps([1, 2, 3]))


# ---------------------------------------------------------------------------
# _process_message
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_process_message_success() -> None:
    msg = _make_message(json.dumps({"job_id": "test-job-1"}))
    await _process_message(msg)  # should not raise


@pytest.mark.asyncio
async def test_process_message_plain_text() -> None:
    msg = _make_message("plain-job-id")
    await _process_message(msg)


# ---------------------------------------------------------------------------
# _install_signal_handlers (Windows: falls back to signal.signal)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_install_signal_handlers_sets_event() -> None:
    stop_event = asyncio.Event()
    _install_signal_handlers(stop_event)
    # Just verify no errors — signal handlers registered


# ---------------------------------------------------------------------------
# _configure_logging
# ---------------------------------------------------------------------------


def test_configure_logging_does_not_raise() -> None:
    with patch("ats_checker.worker.get_settings") as mock_settings:
        mock_settings.return_value = SimpleNamespace(log_level="info")
        _configure_logging()


# ---------------------------------------------------------------------------
# run_worker — no connection string
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_run_worker_no_connection_string_returns() -> None:
    with patch("ats_checker.worker.get_settings") as mock_settings:
        mock_settings.return_value = SimpleNamespace(
            service_bus_connection_string=None,
            log_level="info",
        )
        await run_worker()


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------


def test_main_calls_run_worker() -> None:
    with (
        patch("ats_checker.worker._configure_logging"),
        patch("ats_checker.worker.asyncio.run") as mock_run,
    ):
        main()
        mock_run.assert_called_once()


def test_main_handles_keyboard_interrupt() -> None:
    with (
        patch("ats_checker.worker._configure_logging"),
        patch("ats_checker.worker.asyncio.run", side_effect=KeyboardInterrupt),
    ):
        main()  # should not raise
