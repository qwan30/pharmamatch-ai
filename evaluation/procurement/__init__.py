"""Offline benchmark harness, deterministic scorer, and cluster stats for Step 4."""

from .adapters import (
    AdapterCallResult,
    BudgetExceededError,
    DataScopeViolationError,
    DeterministicD0Adapter,
    ModelPin,
    PilotControlFailedError,
    RealLLMAdapter,
    RealModelAuthorizationPendingError,
    ResearchAdapter,
    SpendLedger,
    StubFallbackForbiddenError,
    TurnBudget,
    WP09W0Adapter,
    run_pilot_controls,
)
from .scorer import (
    CRITICAL_ERROR_TYPES,
    CaseScore,
    score_case_output,
    verify_scorer_on_fixed_errors,
)
from .stats import (
    aggregate_case_means,
    cost_per_success,
    cost_ratio,
    paired_cluster_bootstrap,
    simulate_cluster_power,
    stratified_ipw_score,
)

__all__ = [
    "CRITICAL_ERROR_TYPES",
    "AdapterCallResult",
    "BudgetExceededError",
    "CaseScore",
    "DataScopeViolationError",
    "DeterministicD0Adapter",
    "ModelPin",
    "PilotControlFailedError",
    "RealLLMAdapter",
    "RealModelAuthorizationPendingError",
    "ResearchAdapter",
    "SpendLedger",
    "StubFallbackForbiddenError",
    "TurnBudget",
    "WP09W0Adapter",
    "aggregate_case_means",
    "cost_per_success",
    "cost_ratio",
    "paired_cluster_bootstrap",
    "run_pilot_controls",
    "score_case_output",
    "simulate_cluster_power",
    "stratified_ipw_score",
    "verify_scorer_on_fixed_errors",
]
