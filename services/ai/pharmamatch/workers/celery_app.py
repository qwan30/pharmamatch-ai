from __future__ import annotations

import os
import ssl
from typing import Any
from urllib.parse import urlsplit

from celery import Celery  # type: ignore[import-untyped]

DEFAULT_BROKER_URL = "redis://broker:6379/0"

STAGE_ROUTING: dict[str, tuple[str, str]] = {
    "DOCUMENT_SCAN": ("scan", "pharmamatch.scan.document"),
    "DOCUMENT_EXTRACT": ("extract", "pharmamatch.extract.document"),
    "MATCH_ROWS": ("match", "pharmamatch.match.document"),
    "CATALOG_INDEX_REBUILD": ("index", "pharmamatch.index.rebuild"),
}

STAGE_ALLOWED_QUEUES: dict[str, frozenset[str]] = {
    stage: frozenset({queue}) for stage, (queue, _task) in STAGE_ROUTING.items()
}
STAGE_ALLOWED_QUEUES["DOCUMENT_EXTRACT"] = frozenset({"extract", "ocr"})


def _broker_tls(url: str) -> dict[str, object] | None:
    ca = os.getenv("BROKER_CA_PEM")
    if url == DEFAULT_BROKER_URL and ca is None:
        return None
    parts = urlsplit(url)
    if (
        parts.scheme != "rediss"
        or not parts.hostname
        or not parts.password
        or not ca
        or any(char in url for char in ";?#\r\n")
    ):
        raise ValueError("invalid broker configuration")
    return {
        "ssl_cert_reqs": ssl.CERT_REQUIRED,
        "ssl_check_hostname": True,
        "ssl_ca_data": ca,
    }


def create_celery_app(broker_url: str | None = None) -> Any:
    url = os.getenv("CELERY_BROKER_URL") or broker_url or DEFAULT_BROKER_URL
    if os.getenv("CELERY_BROKER_READ_URL") or os.getenv("CELERY_BROKER_WRITE_URL"):
        raise ValueError("unsupported split broker configuration")
    tls = _broker_tls(url)
    app: Any = Celery(
        "pharmamatch",
        broker=url,
        backend=None,
        include=[
            "pharmamatch.workers.scan_worker",
            "pharmamatch.workers.extract_worker",
            "pharmamatch.workers.match_worker",
            "pharmamatch.workers.index_worker",
        ],
    )
    app.conf.update(
        broker_use_ssl=tls,
        result_backend=None,
        task_ignore_result=True,
        task_acks_late=True,
        task_reject_on_worker_lost=True,
        worker_prefetch_multiplier=1,
        broker_connection_retry_on_startup=True,
        broker_connection_max_retries=5,
        broker_transport_options={"visibility_timeout": 600},
        task_serializer="json",
        accept_content=["json"],
        result_serializer="json",
        task_default_queue="general",
        task_routes={
            task_name: {"queue": queue_name}
            for queue_name, task_name in STAGE_ROUTING.values()
        },
        task_soft_time_limit=60,
        task_time_limit=90,
        worker_hijack_root_logger=False,
    )
    return app


celery_app: Any = create_celery_app()


def enqueue_task(
    *,
    task_name: str,
    kwargs: dict[str, Any],
    queue: str,
    task_id: str,
    headers: dict[str, str],
) -> str:
    celery_app.send_task(
        task_name,
        kwargs=kwargs,
        queue=queue,
        task_id=task_id,
        headers=headers,
        retry=False,
    )
    return task_id
