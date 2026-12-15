"""Atomic turn-level budget ledger for bounded single and multi-agent Copilot turns."""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import TypedDict


class TurnBudgetExceeded(RuntimeError):
    """Raised when a turn exceeds tool, concurrency, token, model-turn, or wall-clock limits."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class TurnBudgetSnapshot(TypedDict):
    modelTurns: int
    toolCalls: int
    graphSteps: int
    inputTokens: int
    outputTokens: int
    activeReads: int
    peakConcurrentReads: int
    cancelled: bool


class TurnBudgetLedger:
    """Atomic per-turn resource reservation shared across all branches, specialists, and retries."""

    def __init__(
        self,
        *,
        max_model_turns: int = 5,
        max_tool_calls: int = 6,
        max_concurrent_reads: int = 2,
        deadline_s: float = 45.0,
        max_input_tokens: int = 12_000,
        max_output_tokens: int = 1_500,
        reserved_synthesis_output_tokens: int = 300,
    ) -> None:
        if not 1 <= max_model_turns <= 5:
            raise ValueError("max_model_turns must be between 1 and 5")
        if not 0 <= reserved_synthesis_output_tokens <= max_output_tokens:
            raise ValueError("invalid synthesis reserve")
        self.max_model_turns = max_model_turns
        self.max_tool_calls = max_tool_calls
        self.max_concurrent_reads = max_concurrent_reads
        self.deadline_s = deadline_s
        self.max_input_tokens = max_input_tokens
        self.max_output_tokens = max_output_tokens
        self.reserved_synthesis_output_tokens = reserved_synthesis_output_tokens
        self._deadline_mono = time.monotonic() + deadline_s
        self._lock = asyncio.Lock()
        self._model_turns = 0
        self._tool_calls = 0
        self._graph_steps = 0
        self._input_tokens = 0
        self._output_tokens = 0
        self._active_reads = 0
        self._peak_concurrent_reads = 0
        self._cancelled = False
        self._next_tool_seq = 0

    def remaining_seconds(self) -> float:
        return max(0.0, self._deadline_mono - time.monotonic())

    async def cancel(self) -> None:
        async with self._lock:
            self._cancelled = True

    def _check_alive_unlocked(self) -> None:
        if self._cancelled:
            raise TurnBudgetExceeded("TURN_CANCELLED")
        if time.monotonic() >= self._deadline_mono:
            raise TurnBudgetExceeded("TURN_TIMEOUT")

    async def record_graph_step(self) -> int:
        async with self._lock:
            self._check_alive_unlocked()
            self._graph_steps += 1
            return self._graph_steps

    async def reserve_model_turn(
        self,
        *,
        input_tokens: int,
        output_tokens: int,
        is_synthesis: bool = False,
    ) -> int:
        if input_tokens < 0 or output_tokens < 0:
            raise ValueError("negative token reservation")
        async with self._lock:
            self._check_alive_unlocked()
            if self._model_turns + 1 > self.max_model_turns:
                raise TurnBudgetExceeded("MODEL_TURN_LIMIT")
            if self._input_tokens + input_tokens > self.max_input_tokens:
                raise TurnBudgetExceeded("INPUT_TOKEN_LIMIT")
            output_cap = (
                self.max_output_tokens
                if is_synthesis
                else self.max_output_tokens - self.reserved_synthesis_output_tokens
            )
            if self._output_tokens + output_tokens > output_cap:
                raise TurnBudgetExceeded("OUTPUT_TOKEN_LIMIT")
            self._model_turns += 1
            self._input_tokens += input_tokens
            self._output_tokens += output_tokens
            return self._model_turns

    async def reserve_tool_call(self) -> int:
        async with self._lock:
            self._check_alive_unlocked()
            if self._tool_calls + 1 > self.max_tool_calls:
                raise TurnBudgetExceeded("TOOL_CALL_LIMIT")
            self._tool_calls += 1
            self._next_tool_seq += 1
            return self._next_tool_seq

    @asynccontextmanager
    async def read_slot(self) -> AsyncGenerator[None, None]:
        async with self._lock:
            self._check_alive_unlocked()
            if self._active_reads + 1 > self.max_concurrent_reads:
                raise TurnBudgetExceeded("CONCURRENT_READ_LIMIT")
            self._active_reads += 1
            self._peak_concurrent_reads = max(
                self._peak_concurrent_reads, self._active_reads
            )
        try:
            yield
        finally:
            async with self._lock:
                self._active_reads = max(0, self._active_reads - 1)

    async def snapshot(self) -> TurnBudgetSnapshot:
        async with self._lock:
            return {
                "modelTurns": self._model_turns,
                "toolCalls": self._tool_calls,
                "graphSteps": self._graph_steps,
                "inputTokens": self._input_tokens,
                "outputTokens": self._output_tokens,
                "activeReads": self._active_reads,
                "peakConcurrentReads": self._peak_concurrent_reads,
                "cancelled": self._cancelled,
            }
