"""Attempt-local, inclusive timings of logical calls. No request data is recorded."""

from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from time import monotonic_ns
from typing import Literal

Stage = Literal["OCR", "EXTRACTION", "EMBEDDING", "RETRIEVAL", "RERANKING", "MATCHING"]


@dataclass
class _Timing:
    elapsed_ns: int = 0
    calls: int = 0
    failures: int = 0
    degraded: bool = False

    def status(self) -> str:
        if not self.calls:
            return "SKIPPED"
        if self.failures == self.calls:
            return "FAILED"
        if self.failures or self.degraded:
            return "DEGRADED"
        return "SUCCEEDED"


_current: ContextVar[dict[Stage, _Timing] | None] = ContextVar(
    "stage_timings", default=None
)


class AttemptTimings:
    def __init__(self, *stages: Stage):
        self._timings: dict[Stage, _Timing] = {stage: _Timing() for stage in stages}

    def degraded(self, stage: Stage) -> bool:
        return self._timings[stage].status() in {"FAILED", "DEGRADED"}

    @contextmanager
    def collect(self) -> Generator[None]:
        token = _current.set(self._timings)
        try:
            yield
        finally:
            _current.reset(token)

    def observations(self) -> list[dict[str, object]]:
        return [
            {
                "stage": stage,
                "status": timing.status(),
                "durationMs": min(86_400_000, timing.elapsed_ns // 1_000_000),
                "calls": min(1_000_000, timing.calls),
            }
            for stage, timing in self._timings.items()
        ]


@contextmanager
def measure(stage: Stage) -> Generator[_Timing]:
    active = _current.get()
    if active is None:
        yield _Timing()
        return
    timing = active[stage]
    start = monotonic_ns()
    timing.calls += 1
    try:
        yield timing
    except BaseException:
        timing.failures += 1
        raise
    finally:
        timing.elapsed_ns += monotonic_ns() - start
