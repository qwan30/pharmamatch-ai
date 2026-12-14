"""Offline HTTP response policy simulator. No client, socket, or real endpoint."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from random import uniform
from time import sleep

from pharmamatch_data.sources import Source, authorize

MAX_BYTES = 25 * 1024 * 1024


@dataclass(frozen=True)
class Reply:
    status: int
    body: bytes = b""
    mime: str = "text/csv"
    retry_after: int = 0


def fetch_fixture(
    source: Source,
    responses: Iterable[Reply | TimeoutError],
    *,
    wait: Callable[[float], None] = sleep,
) -> bytes:
    stream = iter(responses)
    for attempt in range(4):
        authorize(source, "fetch")
        response = next(stream, TimeoutError())
        minimum = 0
        if isinstance(response, Reply):
            if len(response.body) > MAX_BYTES:
                raise ValueError("source response exceeds size limit")
            if (
                response.status in (401, 403)
                or 300 <= response.status < 400
                or b"captcha" in response.body.lower()
            ):
                raise PermissionError("access denied or redirect refused")
            if response.status == 200:
                if response.mime != "text/csv" or not response.body:
                    raise ValueError("unexpected MIME or empty input")
                return response.body
            if response.status != 429 and not 500 <= response.status < 600:
                raise ValueError("non-retryable response")
            minimum = response.retry_after
        if not 0 <= minimum <= 30 or attempt == 3:
            break
        wait(max(minimum, 2**attempt + uniform(0, 1)))
    raise TimeoutError("source retry budget exceeded")
