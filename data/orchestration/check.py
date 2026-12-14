"""Inspect persisted Airflow state after running the local Dag bundle."""

import asyncio
import json
import runpy
import socket
from unittest.mock import patch

import airflow
from airflow import settings
from airflow.models.pool import Pool
from airflow.models.xcom import get_xcom_model
from airflow.utils.session import create_session


def main():
    with (
        patch.object(socket.socket, "connect", side_effect=AssertionError("network during import")),
        patch.object(socket, "getaddrinfo", side_effect=AssertionError("DNS during import")),
    ):
        dag = runpy.run_path("/runner/dags/dp_warehouse_publish.py")["dag"]
    task = dag.get_task("publish")
    pool = Pool.create_or_update_pool("dp_publisher", 1, "Synthetic warehouse", False)
    if (
        task.pool != pool.pool
        or pool.slots != 1
        or task.pool_slots != 1
        or task.retries != 1
        or not task.retry_exponential_backoff
        or task.execution_timeout.total_seconds() != 420
        or dag.max_active_runs != 1
        or dag.max_active_tasks != 1
        or dag.catchup
    ):
        raise RuntimeError("Unbounded DAG")
    run = dag.test()
    with create_session() as session:
        tasks = run.get_task_instances(session=session)
        if len(tasks) != 2 or any(t.state != "success" for t in tasks):
            raise RuntimeError("Incomplete Airflow task set")
        query = get_xcom_model().get_many(run_id=run.run_id, dag_ids=dag.dag_id)
        rows = session.scalars(query).all()
        if len(rows) != 1 or rows[0].task_id != "publish" or rows[0].key != "return_value":
            raise RuntimeError("Unexpected XCom entries")
        report = {
            "airflow": airflow.__version__,
            "dag_id": dag.dag_id,
            "run_id": run.run_id,
            "state": run.state,
            "pool": task.pool,
            "slots": pool.slots,
            "retries": task.retries,
            "timeout_seconds": int(task.execution_timeout.total_seconds()),
            "xcom_count": len(rows),
            "release_id": rows[0].value,
            "tasks": {t.task_id: {"state": t.state, "attempt": t.try_number} for t in tasks},
        }
        print("DAG_REPORT=" + json.dumps(report))


if __name__ == "__main__":
    try:
        main()
    finally:
        asyncio.run(settings.dispose_async_engine())
