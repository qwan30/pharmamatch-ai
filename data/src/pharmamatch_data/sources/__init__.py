"""Versioned, deny-by-default acquisition policy for the synthetic profile."""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

ROOT = Path(__file__).resolve().parents[4]
REGISTRY_PATH = ROOT / "datasets" / "sources" / "registry.json"
Decision = Literal["allowed", "denied", "pending"]
ACTION_NAMES = (
    "fetch",
    "local_process",
    "external_model_transfer",
    "redistribute_raw",
    "redistribute_derived",
    "public_demo",
)


class Contract(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True, hide_input_in_errors=True)


class Rights(Contract):
    fetch: Decision
    local_process: Decision
    external_model_transfer: Decision
    redistribute_raw: Decision
    redistribute_derived: Decision
    public_demo: Decision
    reviewed_at: AwareDatetime | None
    expires_at: AwareDatetime | None
    evidence_ref: str | None
    terms_url: str | None


class Freshness(Contract):
    mode: Literal["manual"]
    max_age_hours: int | None = Field(gt=0)


class Source(Contract):
    source_id: str = Field(pattern=r"^[a-z][a-z0-9_]{1,63}$")
    registry_version: int = Field(ge=1)
    authority: str = Field(min_length=1)
    landing_url: str | None
    owner_group: str = Field(min_length=1)
    access_mode: Literal["fixture", "manual_export", "unavailable"]
    status: Literal["approved", "blocked_permission", "pending_rights_review", "withdrawn"]
    rights: Rights
    allowed_hosts: tuple[str, ...]
    format_allowlist: tuple[str, ...]
    freshness_policy: Freshness
    schedule: None
    adapter_version: str
    sensitivity: str
    retention_policy_id: str
    fixture_sha256: str | None = Field(pattern=r"^[a-f0-9]{64}$")


Registry = TypeAdapter(list[Source])


def _unique_fields(fields: list[tuple[str, object]]) -> dict:
    parsed = dict(fields)
    if len(parsed) != len(fields):
        raise ValueError("duplicate field in registry")
    return parsed


def load_registry(path: Path | None = None) -> dict[str, Source]:
    try:
        raw = (path or REGISTRY_PATH).read_bytes()
        json.loads(raw, object_pairs_hook=_unique_fields)
        versions = Registry.validate_json(raw)
    except (ValidationError, json.JSONDecodeError):
        raise ValueError("invalid source registry") from None
    if not versions:
        raise ValueError("empty source registry")
    active: dict[str, Source] = {}
    for source in versions:
        prior = active.get(source.source_id)
        if source.registry_version != (prior.registry_version + 1 if prior else 1):
            raise ValueError("source versions must be consecutive and unique")
        active[source.source_id] = source
    return active


KINDS = ("registration", "correction", "award", "rfq")


def check_rights(metadata):
    if hashlib.sha256(REGISTRY_PATH.read_bytes()).hexdigest() != metadata.get("rights_sha256"):
        raise PermissionError("registry changed")
    registry = load_registry()
    for kind in KINDS:
        source = registry.get("synthetic_" + kind)
        if source is None:
            raise PermissionError("missing source")
        authorize(source, "local_process")


def authorize(source: Source, action: str) -> None:
    now = datetime.now(UTC)
    rights = source.rights
    if (
        action not in ("fetch", "local_process")
        or source.source_id
        not in {
            "synthetic_registration",
            "synthetic_correction",
            "synthetic_award",
            "synthetic_rfq",
        }
        or source.status != "approved"
        or source.access_mode != "fixture"
        or source.sensitivity != "SYNTHETIC"
        or source.adapter_version != "fixture-csv-v1"
        or source.format_allowlist != ("csv",)
        or not source.fixture_sha256
        or not rights.evidence_ref
        or not rights.reviewed_at
        or rights.reviewed_at > now
        or rights.expires_at is None
        or rights.expires_at <= now
        or getattr(rights, action) != "allowed"
        or load_registry().get(source.source_id) != source
    ):
        raise PermissionError("action denied by current source policy")
