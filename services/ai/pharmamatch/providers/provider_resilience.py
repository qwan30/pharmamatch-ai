"""Bounded retry, circuit-breaker, and concurrency controls for provider calls."""

from __future__ import annotations

import math
import random
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC
from email.utils import parsedate_to_datetime
from typing import TypeVar

T = TypeVar("T")


class ProviderResilienceError(RuntimeError):
    """Base error for local resilience controls."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class CircuitOpenError(ProviderResilienceError):
    def __init__(self, key: str) -> None:
        super().__init__("PROVIDER_CIRCUIT_OPEN", f"provider circuit is open: {key}")


class ConcurrencyLimitError(ProviderResilienceError):
    def __init__(self, key: str) -> None:
        super().__init__(
            "PROVIDER_CONCURRENCY_LIMIT",
            f"provider concurrency limit reached: {key}",
        )


def parse_retry_after(value: str | None, *, now: float | None = None) -> float | None:
    """Parse a Retry-After seconds or HTTP-date value into nonnegative seconds."""
    if value is None or not value.strip():
        return None
    text = value.strip()
    try:
        seconds = float(text)
    except ValueError:
        try:
            parsed = parsedate_to_datetime(text)
        except (TypeError, ValueError, OverflowError):
            return None
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=UTC)
        seconds = parsed.timestamp() - (time.time() if now is None else now)
    if not math.isfinite(seconds):
        return None
    if seconds < 0:
        return 0.0
    return seconds


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    max_attempts: int = 3
    base_delay_seconds: float = 0.25
    max_delay_seconds: float = 4.0
    jitter_ratio: float = 0.25

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be positive")
        if self.base_delay_seconds < 0:
            raise ValueError("base_delay_seconds must be nonnegative")
        if self.max_delay_seconds < self.base_delay_seconds:
            raise ValueError("max_delay_seconds must cover base delay")
        if not 0 <= self.jitter_ratio <= 1:
            raise ValueError("jitter_ratio must be between zero and one")

    def delay_seconds(
        self, attempt: int, retry_after_seconds: float | None = None
    ) -> float:
        exponential = min(
            self.max_delay_seconds,
            self.base_delay_seconds * (2 ** max(0, attempt - 1)),
        )
        jitter = random.uniform(0.0, exponential * self.jitter_ratio)
        delay = min(self.max_delay_seconds, exponential + jitter)
        if retry_after_seconds is not None:
            delay = max(
                delay, min(self.max_delay_seconds, max(0.0, retry_after_seconds))
            )
        return delay


class CircuitBreaker:
    """Thread-safe closed/open/half-open circuit state."""

    def __init__(
        self,
        *,
        failure_threshold: int = 3,
        reset_timeout_seconds: float = 30.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if failure_threshold < 1:
            raise ValueError("failure_threshold must be positive")
        if reset_timeout_seconds <= 0:
            raise ValueError("reset_timeout_seconds must be positive")
        self.failure_threshold = failure_threshold
        self.reset_timeout_seconds = reset_timeout_seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._state = "closed"
        self._failures = 0
        self._opened_at = 0.0
        self._probe_in_flight = False

    @property
    def state(self) -> str:
        with self._lock:
            self._refresh_open_state()
            return self._state

    def allow_request(self) -> bool:
        with self._lock:
            self._refresh_open_state()
            if self._state == "closed":
                return True
            if self._state == "half_open" and not self._probe_in_flight:
                self._probe_in_flight = True
                return True
            return False

    def record_success(self) -> None:
        with self._lock:
            self._state = "closed"
            self._failures = 0
            self._opened_at = 0.0
            self._probe_in_flight = False

    def record_failure(self) -> None:
        with self._lock:
            if self._state == "half_open":
                self._state = "open"
                self._opened_at = self._clock()
                self._probe_in_flight = False
                return
            self._failures += 1
            if self._failures >= self.failure_threshold:
                self._state = "open"
                self._opened_at = self._clock()

    def cancel_probe(self) -> None:
        with self._lock:
            if self._state == "half_open":
                self._probe_in_flight = False

    def _refresh_open_state(self) -> None:
        if (
            self._state == "open"
            and self._clock() - self._opened_at >= self.reset_timeout_seconds
        ):
            self._state = "half_open"
            self._probe_in_flight = False


class ConcurrencyLimiter:
    """Non-blocking thread-safe limiter for one provider key."""

    def __init__(self, max_concurrent: int = 8) -> None:
        if max_concurrent < 1:
            raise ValueError("max_concurrent must be positive")
        self.max_concurrent = max_concurrent
        self._semaphore = threading.BoundedSemaphore(max_concurrent)
        self._lock = threading.Lock()
        self._in_flight = 0

    @property
    def in_flight(self) -> int:
        with self._lock:
            return self._in_flight

    def acquire(self, key: str) -> None:
        if not self._semaphore.acquire(blocking=False):
            raise ConcurrencyLimitError(key)
        with self._lock:
            self._in_flight += 1

    def release(self) -> None:
        with self._lock:
            self._in_flight -= 1
        self._semaphore.release()


class ProviderResilience:
    """Coordinates retries, circuit state, and bounded concurrent requests."""

    def __init__(
        self,
        key: str,
        *,
        retry_policy: RetryPolicy | None = None,
        circuit_breaker: CircuitBreaker | None = None,
        limiter: ConcurrencyLimiter | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.key = key
        self.retry_policy = retry_policy or RetryPolicy()
        self.circuit_breaker = circuit_breaker or CircuitBreaker()
        self.limiter = limiter or ConcurrencyLimiter()
        self._sleep = sleep

    def execute(
        self,
        operation: Callable[[], T],
        *,
        retryable: Callable[[BaseException], bool] | None = None,
        max_attempts: int | None = None,
    ) -> T:
        attempts = (
            self.retry_policy.max_attempts if max_attempts is None else max_attempts
        )
        if attempts < 1:
            raise ValueError("max_attempts must be positive")
        if not self.circuit_breaker.allow_request():
            raise CircuitOpenError(self.key)
        try:
            self.limiter.acquire(self.key)
        except ConcurrencyLimitError:
            self.circuit_breaker.cancel_probe()
            raise
        try:
            should_retry = retryable or _has_retryable_flag
            for attempt in range(1, attempts + 1):
                try:
                    result = operation()
                except Exception as exc:
                    if not should_retry(exc):
                        self.circuit_breaker.cancel_probe()
                        raise
                    if attempt >= attempts:
                        self.circuit_breaker.record_failure()
                        raise
                    retry_after = _retry_after_from_exception(exc)
                    self._sleep(self.retry_policy.delay_seconds(attempt, retry_after))
                else:
                    self.circuit_breaker.record_success()
                    return result
            raise AssertionError("retry loop exhausted without a result or exception")
        finally:
            self.limiter.release()


def _has_retryable_flag(exc: BaseException) -> bool:
    return bool(getattr(exc, "retryable", False))


def _retry_after_from_exception(exc: BaseException) -> float | None:
    raw = getattr(exc, "retry_after_seconds", None)
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return max(0.0, float(raw))
    return None


_CONTROLLERS: dict[str, ProviderResilience] = {}
_CONTROLLERS_LOCK = threading.Lock()


def get_provider_resilience(key: str) -> ProviderResilience:
    with _CONTROLLERS_LOCK:
        controller = _CONTROLLERS.get(key)
        if controller is None:
            controller = ProviderResilience(key)
            _CONTROLLERS[key] = controller
        return controller


def reset_provider_resilience() -> None:
    with _CONTROLLERS_LOCK:
        _CONTROLLERS.clear()
