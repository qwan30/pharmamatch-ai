from __future__ import annotations

import re
from typing import Any, cast

from pharmamatch.matching.gates import normalize_identity_text, normalize_quantity
from pharmamatch.parsers.money_and_fields import (
    INGREDIENT_NAME_RE,
    STRENGTH_RE,
    document_strengths,
    dosage_unit,
    extra_ingredient_patterns,
    normalize_text,
)


def _strings(value: Any) -> list[str]:
    if isinstance(value, list):
        return [
            item.strip() for item in cast(list[Any], value) if isinstance(item, str)
        ]
    return []


def _numerator(match: re.Match[str]) -> tuple[str, str]:
    return match[1].replace(",", "."), dosage_unit(match[2]).replace("ui", "iu")


def component_evidence(
    row: dict[str, Any], ingredient_codes: dict[str, str]
) -> tuple[list[dict[str, str]], bool]:
    def canonical_ingredient(name: str) -> str:
        name = normalize_identity_text(name)
        return ingredient_codes.get(name, name)

    raw_name = normalize_text(str(row.get("rawName") or "")) or ""
    raw_strengths = list(
        document_strengths(raw_name, extra_ingredients=ingredient_codes.keys())
    )
    inline = [
        _component(canonical_ingredient(name), match) for match, name in raw_strengths
    ]
    explicit_matches = [
        match
        for text in _strings(row.get("strengthRaw"))
        for match in STRENGTH_RE.finditer(normalize_text(text) or "")
    ]
    explicit = [_component("", match) for match in explicit_matches]
    measurements = [match for match, _ in raw_strengths] + explicit_matches
    conflict = any(
        re.match(r"\s*(?:/|per\b|trên\b)", match.string[match.end() :], re.IGNORECASE)
        is not None
        or normalize_quantity(*_numerator(match)) is None
        or bool(
            match[4]
            and normalize_quantity(match[3] or "1", dosage_unit(match[4])) is None
        )
        for match in measurements
    )
    conflict |= bool(explicit and inline and len(explicit) != len(inline))
    source_names = {
        canonical_ingredient(match[1])
        for match in INGREDIENT_NAME_RE.finditer(raw_name)
    }
    extra_token_re, _ = extra_ingredient_patterns(ingredient_codes.keys())
    if extra_token_re is not None:
        source_names.update(
            canonical_ingredient(match[1])
            for match in extra_token_re.finditer(raw_name)
        )
    names = [canonical_ingredient(name) for name in _strings(row.get("ingredientsRaw"))]
    components = inline or explicit
    if explicit and inline and not conflict:
        for observed, extracted in zip(inline, explicit, strict=True):
            for amount, unit in (
                ("amount", "unit"),
                ("denominatorAmount", "denominatorUnit"),
            ):
                source = normalize_quantity(observed[amount], observed[unit])
                parsed = normalize_quantity(extracted[amount], extracted[unit])
                if source is not None and parsed is not None:
                    conflict |= source != parsed
                elif parsed is not None:
                    observed[amount], observed[unit] = (
                        extracted[amount],
                        extracted[unit],
                    )
    if not components and source_names:
        components = [{"ingredientCode": name} for name in sorted(source_names)]
    elif (
        len(components) == 1
        and len(source_names) == 1
        and not components[0]["ingredientCode"]
    ):
        components[0]["ingredientCode"] = next(iter(source_names))
    if source_names:
        conflict |= bool(
            source_names - {value["ingredientCode"] for value in components}
        )
    if names and len(names) == len(components):
        for name, component in zip(names, components, strict=True):
            field = component["ingredientCode"]
            if (
                field
                and name
                and normalize_identity_text(field) != normalize_identity_text(name)
            ):
                conflict = True
            if not field:
                component["ingredientCode"] = name
    elif names:
        conflict |= any(component["ingredientCode"] for component in components)
        components = [{"ingredientCode": name} for name in names] + components
    return components, conflict


def _component(name: str, match: re.Match[str]) -> dict[str, str]:
    amount, unit = _numerator(match)
    denominator_unit = dosage_unit(match[4] or "").replace("ui", "iu")
    return {
        "ingredientCode": name,
        "amount": amount,
        "unit": unit,
        "denominatorAmount": (match[3] or "1").replace(",", ".")
        if denominator_unit
        else "",
        "denominatorUnit": denominator_unit,
    }
