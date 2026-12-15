from __future__ import annotations

import logging
import os
import secrets
import socket
import threading
from types import TracebackType
from typing import Self

import httpx

from pharmamatch.clients.core_internal import (
    CoreInternalError,
    CoreInternalProtocol,
    StaleFenceError,
)

logger = logging.getLogger(__name__)


def default_worker_id(stage: str) -> str:
    configured = os.getenv("PM_WORKER_ID", "").strip()
    return (configured or f"worker-{stage}-{socket.gethostname()}-{os.getpid()}")[:160]


def default_traceparent() -> str:
    return f"00-{secrets.token_hex(16)}-{secrets.token_hex(8)}-01"


def lease_settings(seconds: int | None, interval: float | None) -> tuple[int, float]:
    if seconds is None:
        seconds = int(os.getenv("PM_JOB_LEASE_SECONDS", "90"))
    if interval is None:
        interval = float(os.getenv("PM_HEARTBEAT_INTERVAL_SECONDS", "20"))
    return seconds, interval


class LeaseHeartbeater:
    def __init__(
        self,
        *,
        core: CoreInternalProtocol,
        job_id: str,
        worker_id: str,
        fence_token: int,
        lease_seconds: int,
        interval_seconds: float,
        request_id: str,
        traceparent: str,
    ) -> None:
        self._core = core
        self._job_id = job_id
        self._worker_id = worker_id
        self._fence_token = fence_token
        self._lease_seconds = lease_seconds
        self._interval_seconds = max(interval_seconds, 0.01)
        self._request_id = request_id
        self._traceparent = traceparent
        self.abort_event = threading.Event()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def _run(self) -> None:
        while not self._stop_event.wait(self._interval_seconds):
            try:
                self._core.heartbeat_job(
                    job_id=self._job_id,
                    worker_id=self._worker_id,
                    fence_token=self._fence_token,
                    lease_seconds=self._lease_seconds,
                    request_id=self._request_id,
                    traceparent=self._traceparent,
                )
            except StaleFenceError:
                self.abort_event.set()
                return
            except (CoreInternalError, httpx.HTTPError, OSError) as exc:
                logger.warning(
                    "Heartbeat transient error for job %s: %s", self._job_id, exc
                )

    def start(self) -> Self:
        self._thread = threading.Thread(
            target=self._run,
            name=f"pm-hb-{self._job_id[:8]}",
            daemon=True,
        )
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)

    def __enter__(self) -> Self:
        return self.start()

    def __exit__(
        self,
        _exc_type: type[BaseException] | None,
        _exc: BaseException | None,
        _tb: TracebackType | None,
    ) -> None:
        self.stop()
