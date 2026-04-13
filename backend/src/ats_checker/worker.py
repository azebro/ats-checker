from __future__ import annotations

import asyncio
import json
import logging
import signal
from collections.abc import Iterable
from typing import Any, cast

from azure.servicebus.aio import ServiceBusClient

from ats_checker.core.config import get_settings

logger = logging.getLogger("ats_checker.worker")


class TransientWorkerError(Exception):
    """Raised when a message can be retried safely."""


class PermanentWorkerError(Exception):
    """Raised when a message should be dead-lettered."""


def _configure_logging() -> None:
    settings = get_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def _message_body_to_text(message: Any) -> str:
    body = message.body

    if isinstance(body, str):
        return body

    if isinstance(body, (bytes, bytearray)):
        return bytes(body).decode("utf-8", errors="replace")

    parts: list[bytes] = []
    try:
        for part in cast(Iterable[Any], body):
            if isinstance(part, (bytes, bytearray)):
                parts.append(bytes(part))
            else:
                parts.append(str(part).encode("utf-8"))
    except TypeError:
        return str(body)

    return b"".join(parts).decode("utf-8", errors="replace")


def _extract_job_id(body_text: str) -> str:
    payload = body_text.strip()
    if not payload:
        raise PermanentWorkerError("message body is empty")

    try:
        decoded = json.loads(payload)
    except json.JSONDecodeError:
        return payload

    if isinstance(decoded, str) and decoded.strip():
        return decoded.strip()

    if isinstance(decoded, dict):
        job_id = decoded.get("job_id")
        if isinstance(job_id, str) and job_id.strip():
            return job_id.strip()
        raise PermanentWorkerError("job_id missing from payload")

    raise PermanentWorkerError("unsupported message payload")


async def _process_message(message: Any) -> None:
    body_text = _message_body_to_text(message)
    logger.info("Received queue message: %s", body_text)

    job_id = _extract_job_id(body_text)
    logger.info("Starting queued validation job %s", job_id)

    await asyncio.sleep(0)

    logger.info("Finished queued validation job %s", job_id)


def _install_signal_handlers(stop_event: asyncio.Event) -> None:
    loop = asyncio.get_running_loop()

    def _request_shutdown(sig: signal.Signals) -> None:
        logger.info("Received %s; shutting down worker", sig.name)
        stop_event.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _request_shutdown, sig)
        except NotImplementedError:
            signal.signal(sig, lambda _signum, _frame, current=sig: _request_shutdown(current))  # type: ignore[misc]


async def run_worker() -> None:
    settings = get_settings()
    connection_string = settings.service_bus_connection_string

    if not connection_string:
        logger.warning(
            "SERVICE_BUS_CONNECTION_STRING is not configured; worker listener will not start."
        )
        return

    stop_event = asyncio.Event()
    _install_signal_handlers(stop_event)

    logger.info("Starting Service Bus worker for queue %s", settings.service_bus_queue)

    async with ServiceBusClient.from_connection_string(connection_string) as client:
        receiver = client.get_queue_receiver(queue_name=settings.service_bus_queue)
        async with receiver:
            while not stop_event.is_set():
                try:
                    messages = await receiver.receive_messages(
                        max_message_count=1,
                        max_wait_time=5,
                    )
                except Exception:
                    logger.exception("Failed to receive messages from Service Bus")
                    await asyncio.sleep(5)
                    continue

                if not messages:
                    continue

                for message in messages:
                    try:
                        await _process_message(message)
                    except asyncio.CancelledError:
                        logger.info("Worker cancellation requested during message processing")
                        raise
                    except PermanentWorkerError as exc:
                        logger.error("Dead-lettering message due to permanent failure: %s", exc)
                        await receiver.dead_letter_message(
                            message,
                            reason="permanent_failure",
                            error_description=str(exc),
                        )
                    except TransientWorkerError as exc:
                        logger.warning("Abandoning message due to transient failure: %s", exc)
                        await receiver.abandon_message(message)
                    except Exception:
                        logger.exception("Unexpected worker failure; abandoning message")
                        await receiver.abandon_message(message)
                    else:
                        await receiver.complete_message(message)

    logger.info("Worker stopped")


def main() -> None:
    _configure_logging()

    try:
        asyncio.run(run_worker())
    except KeyboardInterrupt:
        logger.info("Worker interrupted; exiting")


if __name__ == "__main__":
    main()
