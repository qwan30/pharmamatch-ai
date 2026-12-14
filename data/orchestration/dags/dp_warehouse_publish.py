"""One explicit local batch. The host dispatches only the locked fixture runner."""

import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

from airflow.sdk import DAG, get_current_context, task
from airflow.sdk.exceptions import AirflowFailException

with DAG(
    "dp_warehouse_publish",
    start_date=datetime(2026, 1, 1, tzinfo=UTC),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    max_active_tasks=1,
    dagrun_timeout=timedelta(minutes=15),
    tags=["synthetic", "local"],
) as dag:

    @task(
        pool="dp_publisher",
        retries=1,
        retry_delay=timedelta(seconds=5),
        retry_exponential_backoff=True,
        max_retry_delay=timedelta(seconds=15),
        execution_timeout=timedelta(minutes=7),
    )
    def publish() -> str:
        attempt = get_current_context()["ti"].try_number
        if attempt not in (1, 2):
            raise AirflowFailException("Attempt limit exceeded")
        Path(f"/requests/{attempt}").touch(exist_ok=False)
        reply = Path(f"/replies/{attempt}")
        deadline = time.monotonic() + 390
        while not reply.is_file():
            if time.monotonic() >= deadline:
                raise TimeoutError("Private worker did not acknowledge the request")
            time.sleep(0.5)
        value = reply.read_text(encoding="ascii")
        if value == "retry":
            raise TimeoutError("Private batch timed out")
        if value == "blocked":
            raise AirflowFailException("Private batch rejected")
        try:
            return str(UUID(value))
        except ValueError:
            raise AirflowFailException("Invalid release receipt") from None

    @task(do_xcom_push=False, execution_timeout=timedelta(seconds=30), retries=0)
    def check_receipt(release_id: str):
        if str(UUID(release_id)) != release_id:
            raise AirflowFailException("Invalid release reference")

    check_receipt(publish())
