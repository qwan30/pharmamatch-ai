from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from threading import Event, Lock

import pytest

from pharmamatch.providers.provider_resilience import (
    CircuitBreaker,
    CircuitOpenError,
    ConcurrencyLimiter,
    ConcurrencyLimitError,
    ProviderResilience,
    RetryPolicy,
    parse_retry_after,
)


class RetryableFailure(RuntimeError):
    retryable = True

    def __init__(self, retry_after_seconds: float | None = None) -> None:
        self.retry_after_seconds = retry_after_seconds


class NonRetryableFailure(RuntimeError):
    retryable = False


def test_parse_retry_after_seconds_and_http_date() -> None:
    assert parse_retry_after("2") == 2.0
    assert parse_retry_after("-1") == 0.0
    assert parse_retry_after("NaN") is None
    assert parse_retry_after("Infinity") is None
    assert parse_retry_after("invalid") is None
    assert parse_retry_after("Thu, 01 Jan 1970 00:00:05 GMT", now=0) == 5.0


def test_retryable_errors_are_bounded_and_honor_retry_after() -> None:
    sleeps: list[float] = []
    attempts = 0

    def operation() -> str:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise RetryableFailure(retry_after_seconds=2.0)
        return "ok"

    controller = ProviderResilience(
        "test",
        retry_policy=RetryPolicy(
            max_attempts=3,
            base_delay_seconds=0.1,
            max_delay_seconds=3.0,
            jitter_ratio=0.0,
        ),
        sleep=sleeps.append,
    )
    assert controller.execute(operation) == "ok"
    assert attempts == 3
    assert sleeps == [2.0, 2.0]


def test_non_retryable_error_is_returned_without_sleep() -> None:
    sleeps: list[float] = []
    controller = ProviderResilience("test", sleep=sleeps.append)

    with pytest.raises(NonRetryableFailure):
        controller.execute(lambda: (_ for _ in ()).throw(NonRetryableFailure()))
    assert sleeps == []
    assert controller.circuit_breaker.state == "closed"


def test_circuit_opens_and_allows_one_reset_probe() -> None:
    now = [0.0]
    breaker = CircuitBreaker(
        failure_threshold=2,
        reset_timeout_seconds=5.0,
        clock=lambda: now[0],
    )
    controller = ProviderResilience(
        "test",
        retry_policy=RetryPolicy(max_attempts=1),
        circuit_breaker=breaker,
        sleep=lambda _: None,
    )
    for _ in range(2):
        with pytest.raises(RetryableFailure):
            controller.execute(lambda: (_ for _ in ()).throw(RetryableFailure()))
    assert breaker.state == "open"
    with pytest.raises(CircuitOpenError):
        controller.execute(lambda: "blocked")

    now[0] = 5.0
    assert controller.execute(lambda: "probe") == "probe"
    assert breaker.state == "closed"


def test_limiter_rejection_does_not_stick_half_open_probe() -> None:
    now = [0.0]
    breaker = CircuitBreaker(
        failure_threshold=1,
        reset_timeout_seconds=5.0,
        clock=lambda: now[0],
    )
    limiter = ConcurrencyLimiter(max_concurrent=1)
    controller = ProviderResilience(
        "test",
        retry_policy=RetryPolicy(max_attempts=1),
        circuit_breaker=breaker,
        limiter=limiter,
        sleep=lambda _: None,
    )
    with pytest.raises(RetryableFailure):
        controller.execute(lambda: (_ for _ in ()).throw(RetryableFailure()))
    now[0] = 5.0
    limiter.acquire("occupier")
    try:
        with pytest.raises(ConcurrencyLimitError):
            controller.execute(lambda: "blocked")
    finally:
        limiter.release()
    assert controller.execute(lambda: "probe") == "probe"
    assert breaker.state == "closed"


def test_non_retryable_half_open_probe_releases_probe_reservation() -> None:
    now = [0.0]
    breaker = CircuitBreaker(
        failure_threshold=1,
        reset_timeout_seconds=5.0,
        clock=lambda: now[0],
    )
    controller = ProviderResilience(
        "test",
        retry_policy=RetryPolicy(max_attempts=1),
        circuit_breaker=breaker,
        sleep=lambda _: None,
    )
    with pytest.raises(RetryableFailure):
        controller.execute(lambda: (_ for _ in ()).throw(RetryableFailure()))
    now[0] = 5.0
    with pytest.raises(NonRetryableFailure):
        controller.execute(lambda: (_ for _ in ()).throw(NonRetryableFailure()))
    assert breaker.state == "half_open"
    assert controller.execute(lambda: "probe") == "probe"
    assert breaker.state == "closed"


def test_concurrency_limiter_bounds_in_flight_calls() -> None:
    limiter = ConcurrencyLimiter(max_concurrent=2)
    release = Event()
    started = Event()
    active = 0
    max_active = 0
    lock = Lock()

    def operation() -> str:
        nonlocal active, max_active
        with lock:
            active += 1
            max_active = max(max_active, active)
            if active == 2:
                started.set()
        release.wait(timeout=3)
        with lock:
            active -= 1
        return "ok"

    controller = ProviderResilience("test", limiter=limiter, sleep=lambda _: None)
    with ThreadPoolExecutor(max_workers=3) as pool:
        first = pool.submit(controller.execute, operation)
        second = pool.submit(controller.execute, operation)
        assert started.wait(timeout=3)
        third = pool.submit(controller.execute, operation)
        with pytest.raises(ConcurrencyLimitError):
            third.result(timeout=3)
        release.set()
        assert first.result(timeout=3) == "ok"
        assert second.result(timeout=3) == "ok"
    assert max_active == 2
    assert limiter.in_flight == 0
