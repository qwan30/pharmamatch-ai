from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, cast

MASS_FACTORS_TO_MCG: dict[str, Decimal] = {
    "kg": Decimal(1000000000),
    "g": Decimal(1000000),
    "mg": Decimal(1000),
    "mcg": Decimal(1),
    "ug": Decimal(1),
    "µg": Decimal(1),
    "μg": Decimal(1),
}

VOLUME_FACTORS_TO_UL: dict[str, Decimal] = {
    "l": Decimal(1000000),
    "ml": Decimal(1000),
    "ul": Decimal(1),
    "µl": Decimal(1),
    "μl": Decimal(1),
}

WS_RE = re.compile(r"\s+")


@dataclass(frozen=True)
class ComponentSpec:
    ingredient_code: str
    amount: str
    unit: str
    denominator_amount: str
    denominator_unit: str


def normalize_identity_text(value: str | None) -> str:
    if not value:
        return ""
    return WS_RE.sub(" ", unicodedata.normalize("NFKC", value)).strip().lower()


def fold_vietnamese_for_retrieval(value: str) -> str:
    norm = unicodedata.normalize("NFKD", value).replace("đ", "d").replace("Đ", "D")
    stripped = "".join(ch for ch in norm if not unicodedata.combining(ch))
    return WS_RE.sub(" ", stripped).strip().lower()


def _is_missing_token(value: str | None) -> bool:
    norm = normalize_identity_text(value)
    return not norm or norm == "unknown"


def _normalize_quantity(amount_str: str, unit_str: str) -> tuple[str, Decimal] | None:
    amount_clean = normalize_identity_text(amount_str).replace(",", ".")
    unit_clean = normalize_identity_text(unit_str)
    if (
        not amount_clean
        or not unit_clean
        or amount_clean == "unknown"
        or unit_clean == "unknown"
    ):
        return None
    try:
        dec = Decimal(amount_clean)
    except InvalidOperation:
        return None
    if not dec.is_finite() or dec <= 0:
        return None
    if unit_clean in MASS_FACTORS_TO_MCG:
        return ("mass", (dec * MASS_FACTORS_TO_MCG[unit_clean]).normalize())
    if unit_clean in VOLUME_FACTORS_TO_UL:
        return ("volume", (dec * VOLUME_FACTORS_TO_UL[unit_clean]).normalize())
    return (f"unit:{unit_clean}", dec.normalize())


def _parse_components(raw_list: Any) -> list[ComponentSpec]:
    if not isinstance(raw_list, list):
        return []
    out: list[ComponentSpec] = []
    for raw_item in cast(list[Any], raw_list):
        if not isinstance(raw_item, dict):
            continue
        item = cast(dict[str, Any], raw_item)
        out.append(
            ComponentSpec(
                ingredient_code=normalize_identity_text(
                    str(item.get("ingredientCode") or "")
                ),
                amount=str(item.get("amount") or ""),
                unit=str(item.get("unit") or ""),
                denominator_amount=str(item.get("denominatorAmount") or "1"),
                denominator_unit=str(item.get("denominatorUnit") or ""),
            )
        )
    return out


def evaluate_gates_from_dict(
    observed: dict[str, Any], candidate: dict[str, Any]
) -> dict[str, Any]:
    id_val = normalize_identity_text(str(observed.get("identifierValue") or ""))
    id_verified = bool(observed.get("identifierVerified", False))
    id_matches = bool(observed.get("identifierMatchesSku", False))
    id_conflict = bool(observed.get("identifierConflict", False))
    cand_mapping_verified = bool(candidate.get("mappingVerified", False))

    if not id_val:
        g01 = "NOT_APPLICABLE"
    elif id_conflict:
        g01 = "CONFLICT"
    elif id_verified:
        g01 = "PASS" if id_matches else "CONFLICT"
    else:
        g01 = "UNKNOWN"

    verified_mapping_supplies = (
        g01 == "PASS"
        and id_verified
        and id_matches
        and not id_conflict
        and cand_mapping_verified
    )

    obs_brand = normalize_identity_text(str(observed.get("brand") or ""))
    obs_generic_only = bool(observed.get("genericOnly", False))
    cand_brand = normalize_identity_text(str(candidate.get("brand") or ""))
    raw_aliases = candidate.get("verifiedAliases")
    cand_aliases: set[str] = (
        {
            normalize_identity_text(str(a))
            for a in cast(list[Any], raw_aliases)
            if str(a).strip()
        }
        if isinstance(raw_aliases, list)
        else set()
    )

    if obs_generic_only or _is_missing_token(obs_brand):
        g02 = "PASS" if verified_mapping_supplies else "UNKNOWN"
    elif obs_brand == cand_brand or obs_brand in cand_aliases:
        g02 = "PASS"
    else:
        g02 = "CONFLICT"

    obs_comps = _parse_components(observed.get("components"))
    cand_comps = _parse_components(candidate.get("components"))

    obs_by_code = {c.ingredient_code: c for c in obs_comps if c.ingredient_code}
    cand_by_code = {c.ingredient_code: c for c in cand_comps if c.ingredient_code}

    if not obs_by_code:
        g03 = "PASS" if verified_mapping_supplies else "UNKNOWN"
    elif set(obs_by_code) == set(cand_by_code) and len(obs_comps) == len(cand_comps):
        g03 = "PASS"
    else:
        g03 = "CONFLICT"

    if g03 == "CONFLICT":
        g04 = "CONFLICT"
    elif not obs_by_code:
        g04 = "PASS" if verified_mapping_supplies else "UNKNOWN"
    else:
        g04_status = "PASS"
        for code, obs_c in obs_by_code.items():
            cand_c = cand_by_code.get(code)
            if cand_c is None:
                g04_status = "CONFLICT"
                break
            obs_num = _normalize_quantity(obs_c.amount, obs_c.unit)
            cand_num = _normalize_quantity(cand_c.amount, cand_c.unit)
            if obs_num is None:
                if not verified_mapping_supplies:
                    g04_status = "UNKNOWN"
                continue
            if cand_num is None:
                g04_status = "UNKNOWN"
                continue
            if obs_num != cand_num:
                g04_status = "CONFLICT"
                break
            obs_den = _normalize_quantity(
                obs_c.denominator_amount, obs_c.denominator_unit
            )
            cand_den = _normalize_quantity(
                cand_c.denominator_amount, cand_c.denominator_unit
            )
            if obs_den is None:
                if not verified_mapping_supplies:
                    g04_status = "UNKNOWN"
                continue
            if cand_den is None:
                g04_status = "UNKNOWN"
                continue
            if obs_den != cand_den:
                g04_status = "CONFLICT"
                break
        g04 = g04_status

    def _eval_attr(obs_key: str, cand_key: str) -> str:
        obs_v = normalize_identity_text(str(observed.get(obs_key) or ""))
        cand_v = normalize_identity_text(str(candidate.get(cand_key) or ""))
        if _is_missing_token(obs_v):
            return "PASS" if verified_mapping_supplies else "UNKNOWN"
        if _is_missing_token(cand_v):
            return "UNKNOWN"
        return "PASS" if obs_v == cand_v else "CONFLICT"

    g05 = _eval_attr("dosageForm", "dosageForm")
    g06 = _eval_attr("route", "route")
    g07 = _eval_attr("releaseType", "releaseType")
    g08 = _eval_attr("manufacturerCode", "manufacturerCode")

    obs_order = normalize_identity_text(str(observed.get("packOrderUnit") or ""))
    obs_base = normalize_identity_text(str(observed.get("packBaseUnit") or ""))
    obs_count = int(observed.get("packBaseUnitsPerOrderPack") or 0)
    cand_order = normalize_identity_text(str(candidate.get("packOrderUnit") or ""))
    cand_base = normalize_identity_text(str(candidate.get("packBaseUnit") or ""))
    cand_count = int(candidate.get("packBaseUnitsPerOrderPack") or 0)

    if _is_missing_token(obs_order) or _is_missing_token(obs_base) or obs_count <= 0:
        g09 = "PASS" if verified_mapping_supplies else "UNKNOWN"
    elif (
        _is_missing_token(cand_order) or _is_missing_token(cand_base) or cand_count <= 0
    ):
        g09 = "UNKNOWN"
    elif (obs_order, obs_base, obs_count) == (cand_order, cand_base, cand_count):
        g09 = "PASS"
    else:
        g09 = "CONFLICT"

    cand_status = normalize_identity_text(str(candidate.get("status") or ""))
    cand_complete = bool(candidate.get("completeIdentity", True))
    cand_index_current = bool(candidate.get("indexCurrent", True))
    if cand_status != "active":
        g10 = "CONFLICT"
    elif not cand_complete or not cand_index_current:
        g10 = "UNKNOWN"
    else:
        g10 = "PASS"

    evidence_ok = bool(observed.get("evidenceSupported", False))
    has_critical = bool(observed.get("hasCriticalIssue", False))
    g11 = "PASS" if (evidence_ok and not has_critical) else "UNKNOWN"

    gates = {
        "G01": g01,
        "G02": g02,
        "G03": g03,
        "G04": g04,
        "G05": g05,
        "G06": g06,
        "G07": g07,
        "G08": g08,
        "G09": g09,
        "G10": g10,
        "G11": g11,
    }
    has_conflict = any(v == "CONFLICT" for v in gates.values())
    has_unknown = any(v == "UNKNOWN" for v in gates.values())
    all_passed = not has_conflict and not has_unknown
    return {
        **gates,
        "allPassed": all_passed,
        "hasConflict": has_conflict,
        "hasUnknown": has_unknown,
        "eligibleForAuto": all_passed,
    }
