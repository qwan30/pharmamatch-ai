"""Measure the ordinary Core read paths on the local synthetic stack."""

from __future__ import annotations

import argparse
import json
import math
import subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener
from uuid import uuid4

from tests.wp03_helpers import CORE_ORIGIN, ROOT, TENANT_A, load_env, oidc_token

PATHS = (
    "/api/v1/catalog/skus?limit=25",
    "/api/v1/purchase-orders?limit=25",
    "/api/v1/inventory/stock?limit=25",
)
ACCOUNTS = ("admin", "buyer", "manager")
TARGET_MS = 300
INTERVAL_SECONDS = 0.65


class LocalToken:
    def __init__(self, env: dict[str, str]):
        self.env = env
        self.tokens: dict[str, str] = {}
        self.renew_after: dict[str, float] = {}
        self.lock = Lock()

    def get(self, account: str = "admin") -> str:
        with self.lock:
            now = monotonic()
            if account not in self.tokens or now >= self.renew_after.get(account, 0.0):
                self.tokens[account] = oidc_token(account, self.env)
                self.renew_after[account] = now + 180
            return self.tokens[account]


def measure(user: int, workers: int, token: LocalToken, start: float, deadline: float):
    opener = build_opener(ProxyHandler({}))
    account = ACCOUNTS[user % len(ACCOUNTS)]
    sleep(min(user * INTERVAL_SECONDS, max(deadline - monotonic(), 0)))
    results = {path: ([], Counter()) for path in PATHS}
    index = user
    while monotonic() < deadline:
        path = PATHS[index % len(PATHS)]
        index += 1
        headers = {
            "Authorization": "Bearer " + token.get(account),
            "X-Organization-Id": TENANT_A,
        }
        before = monotonic()
        try:
            with opener.open(
                Request(CORE_ORIGIN + path, headers=headers), timeout=5
            ) as response:
                payload = json.load(response)
                code = (
                    str(response.status)
                    if isinstance(payload.get("data"), list)
                    else "INVALID_RESPONSE"
                )
        except HTTPError as error:
            code = str(error.code)
            error.close()
        except (URLError, OSError, ValueError):
            code = "TRANSPORT_OR_JSON_ERROR"
        elapsed = (monotonic() - before) * 1000
        if before >= start:
            timings, outcomes = results[path]
            outcomes[code] += 1
            if code == "200":
                timings.append(elapsed)
        interval = INTERVAL_SECONDS * workers - elapsed / 1000
        sleep(max(0, min(interval, deadline - monotonic())))
    return results


def percentile(timings: list[float], quantile: float) -> float | None:
    return (
        round(timings[math.ceil(quantile * len(timings)) - 1], 2) if timings else None
    )


def run_stage(workers: int, token: LocalToken, warmup: int, steady: int):
    start = monotonic() + warmup
    deadline = start + steady
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [
            pool.submit(measure, user, workers, token, start, deadline)
            for user in range(workers)
        ]
        results = [future.result() for future in futures]
    breakdown = {}
    for path in PATHS:
        timings = sorted(duration for worker in results for duration in worker[path][0])
        outcomes = Counter()
        for worker in results:
            outcomes.update(worker[path][1])
        p95 = percentile(timings, 0.95)
        breakdown[path] = {
            "outcomes": dict(outcomes),
            "p95_ms": p95,
            "p99_ms": percentile(timings, 0.99),
            "successful_requests_per_second": round(len(timings) / steady, 2),
            "ordinary_read_target_met": (
                p95 is not None
                and p95 <= TARGET_MS
                and outcomes.total() == len(timings)
            ),
        }
    return {"virtual_users": workers, "endpoints": breakdown}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--warmup", type=int, default=120)
    parser.add_argument("--steady", type=int, default=600)
    parser.add_argument("--users", nargs="+", type=int, default=[1, 5, 20])
    parser.add_argument(
        "--report",
        type=Path,
        default=ROOT / "artifacts/wp11/load" / f"{uuid4().hex}.json",
    )
    args = parser.parse_args()
    if (
        args.warmup < 0
        or not 1 <= args.steady <= 3_600
        or not all(1 <= n <= 20 for n in args.users)
    ):
        parser.error("invalid load duration or virtual user count")
    env = load_env()
    if env["PHARMAMATCH_OIDC_ISSUER"] != "http://127.0.0.1:8180/realms/pharmamatch":
        parser.error("the load harness requires the local synthetic realm")
    report = {
        "profile": "local-synthetic",
        "scope": "authenticated Core catalog, purchase order and stock reads",
        "revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "started_at": datetime.now(UTC).isoformat(),
        "warmup_seconds": args.warmup,
        "steady_seconds": args.steady,
        "identity": "rotating local synthetic tenant members (admin, buyer, manager)",
        "accounts": list(ACCOUNTS),
        "offered_requests_per_second": round(1 / INTERVAL_SECONDS, 2),
        "target_p95_ms": TARGET_MS,
        "stages": [],
    }
    token = LocalToken(env)
    for workers in args.users:
        report["stages"].append(run_stage(workers, token, args.warmup, args.steady))
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open("x", encoding="utf-8") as file:
        json.dump(report, file, indent=2, sort_keys=True)
        file.write("\n")
    print(args.report)
    if any(
        not value["ordinary_read_target_met"]
        for stage in report["stages"]
        for value in stage["endpoints"].values()
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
