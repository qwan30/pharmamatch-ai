"""Run one bounded, explicitly authorized provider health-and-generation smoke."""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
AI_ROOT = ROOT / "services" / "ai"
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from pharmamatch.providers.config import AIRuntimeConfig  # noqa: E402
from pharmamatch.providers.provider_registry import (  # noqa: E402
    ProviderRegistry,
    ProviderRegistryError,
)
from pharmamatch.providers.provider_resilience import (  # noqa: E402
    ProviderResilience,
    ProviderResilienceError,
    RetryPolicy,
)

PROVIDER_KEY = "deepseek.generate"
OPERATION = "generate"


class SmokeResponseError(RuntimeError):
    """Raised when the bounded smoke response violates its tiny response contract."""

    code = "MODEL_SCHEMA_INVALID"


def _base_result(cfg: AIRuntimeConfig) -> dict[str, Any]:
    return {
        "provider": "deepseek",
        "model": cfg.deepseek_model,
        "operation": OPERATION,
        "status": "NOT_RUN",
        "attempt_count": 0,
        "fallback_reason": None,
        "latency_ms": None,
        "error_category": None,
        "network_attempted": False,
    }


def _error_category(exc: BaseException) -> str:
    code = getattr(exc, "code", None)
    if isinstance(code, str) and code:
        return code
    if isinstance(exc, TimeoutError):
        return "TIMEOUT"
    if isinstance(exc, ProviderResilienceError):
        return exc.code
    if isinstance(exc, ProviderRegistryError):
        return "PROVIDER_REGISTRY_ERROR"
    return type(exc).__name__.upper()


def _validate_response(response: Any) -> None:
    content = getattr(response, "content", None)
    if not isinstance(content, str):
        raise SmokeResponseError("provider response content is not text")
    try:
        payload = json.loads(content)
    except (TypeError, ValueError) as exc:
        raise SmokeResponseError("provider response is not a JSON object") from exc
    if not isinstance(payload, dict) or payload.get("ok") is not True:
        raise SmokeResponseError("provider response does not satisfy the smoke contract")


def run_smoke(
    *,
    allow_live: bool,
    timeout_seconds: float = 10.0,
    registry: ProviderRegistry | None = None,
    environ: Mapping[str, str] | None = None,
    monotonic: Callable[[], float] = time.monotonic,
) -> tuple[dict[str, Any], int]:
    """Run one provider call and return a redacted result plus process exit code."""
    if timeout_seconds <= 0 or timeout_seconds > 60:
        raise ValueError("timeout_seconds must be between 0 and 60")

    if environ is None:
        cfg = AIRuntimeConfig.from_env()
    else:
        # Keep the production configuration parser as the only environment contract,
        # while allowing tests to supply an isolated mapping without mutating globals.
        import os

        previous = dict(os.environ)
        try:
            os.environ.clear()
            os.environ.update(environ)
            cfg = AIRuntimeConfig.from_env()
        finally:
            os.environ.clear()
            os.environ.update(previous)

    result = _base_result(cfg)
    if not allow_live:
        result["fallback_reason"] = "LIVE_OPT_IN_REQUIRED"
        return result, 0
    if not cfg.is_real:
        result["fallback_reason"] = "MODEL_MODE_NOT_REAL"
        return result, 0

    providers = registry or ProviderRegistry.from_runtime_config(cfg)
    try:
        health = providers.invoke(PROVIDER_KEY, "health")
    except Exception as exc:  # noqa: BLE001 - smoke boundary normalizes provider failures
        result["error_category"] = _error_category(exc)
        result["fallback_reason"] = "PROVIDER_HEALTH_CHECK_FAILED"
        return result, 1
    if health.status != "ready":
        result["fallback_reason"] = (
            "PROVIDER_UNCONFIGURED" if health.status == "unconfigured" else "PROVIDER_BLOCKED"
        )
        result["missing_requirements"] = list(health.missing_requirements)
        result["error_category"] = health.status.upper()
        return result, 1 if health.status == "blocked" else 0

    started = monotonic()
    result["network_attempted"] = True
    resilience = ProviderResilience(
        PROVIDER_KEY,
        retry_policy=RetryPolicy(max_attempts=1, base_delay_seconds=0, max_delay_seconds=0),
    )
    try:
        response = resilience.execute(
            lambda: providers.invoke(
                PROVIDER_KEY,
                OPERATION,
                messages=[
                    {
                        "role": "user",
                        "content": 'Return only the JSON object {"ok":true}.',
                    }
                ],
                json_mode=True,
                max_tokens=8,
                timeout_seconds=timeout_seconds,
                max_attempts=1,
            ),
            max_attempts=1,
        )
        _validate_response(response)
    except Exception as exc:  # noqa: BLE001 - smoke boundary normalizes provider failures
        result["attempt_count"] = 1
        result["latency_ms"] = round((monotonic() - started) * 1000, 3)
        result["error_category"] = _error_category(exc)
        result["fallback_reason"] = "LIVE_PROVIDER_CALL_FAILED"
        return result, 1

    usage = getattr(response, "usage", None)
    result["status"] = "PASS"
    result["attempt_count"] = 1
    result["latency_ms"] = round((monotonic() - started) * 1000, 3)
    if usage is not None:
        result["provider"] = str(getattr(usage, "provider", result["provider"]))
        result["model"] = str(getattr(usage, "model", result["model"]))
        result["usage"] = {
            "input_tokens": int(getattr(usage, "input_tokens", 0)),
            "output_tokens": int(getattr(usage, "output_tokens", 0)),
            "estimated_cost_micro_usd": int(
                getattr(usage, "estimated_cost_micro_usd", 0)
            ),
        }
    return result, 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--allow-live",
        action="store_true",
        help="explicitly authorize one bounded live provider request",
    )
    parser.add_argument("--timeout-seconds", type=float, default=10.0)
    args = parser.parse_args(argv)
    try:
        result, code = run_smoke(
            allow_live=args.allow_live,
            timeout_seconds=args.timeout_seconds,
        )
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
