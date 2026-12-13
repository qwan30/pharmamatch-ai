from __future__ import annotations

import os
from typing import Any

from celery import Celery  # type: ignore[import-untyped]

DEFAULT_BROKER_URL = "redis://broker:6379/0"

STAGE_ROUTING: dict[str, tuple[str, str]] = {
    "DOCUMENT_SCAN": ("scan", "pharmamatch.scan.document"),
    "DOCUMENT_EXTRACT": ("extract", "pharmamatch.extract.document"),
    "MATCH_ROWS": ("match", "pharmamatch.match.document"),
    "CATALOG_INDEX_REBUILD": ("index", "pharmamatch.index.rebuild"),
    "DOCUMENT_PARSE_CHUNK": ("ocr", "pharmamatch.ocr.parse_chunk"),
    "DOCUMENT_EXTRACT_CHUNK": ("extract", "pharmamatch.extract.chunk"),
    "DOCUMENT_MATCH_CHUNK": ("match", "pharmamatch.match.chunk"),
    "DOCUMENT_FINALIZE": ("general", "pharmamatch.document.finalize"),
    "CATALOG_IMPORT": ("index", "pharmamatch.index.catalog_import"),
    "INDEX_BATCH": ("index", "pharmamatch.index.batch"),
    "INDEX_PROMOTE": ("index", "pharmamatch.index.promote"),
    "REPORT_EXPORT": ("general", "pharmamatch.report.export"),
    "EVAL_SHARD": ("eval", "pharmamatch.eval.shard"),
}

STAGE_ALLOWED_QUEUES: dict[str, frozenset[str]] = {
    stage: frozenset({queue}) for stage, (queue, _task) in STAGE_ROUTING.items()
}
STAGE_ALLOWED_QUEUES["DOCUMENT_EXTRACT"] = frozenset({"extract", "ocr"})


def create_celery_app(broker_url: str | None = None) -> Any:
    url = broker_url or os.getenv("CELERY_BROKER_URL") or DEFAULT_BROKER_URL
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
