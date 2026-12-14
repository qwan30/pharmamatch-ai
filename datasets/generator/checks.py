"""Checks independent of generator counters and any candidate model."""

import hashlib

from .groups import SPLITS
from .records import IDENTITY, encode, token

MINIMUM = {
    "matching": 12000,
    "skus": 5000,
    "families": 500,
    "suppliers": 20,
    "offers": 10000,
    "offer_revisions": 10000,
    "copilot": 200,
    "workflows": 50,
}
INPUT_FIELDS = {"row_id", "supplier_id", "supplier_code", "description", *IDENTITY}
OUTCOMES = {
    "exact": "AUTO_MATCHED",
    "noisy": "NEEDS_REVIEW",
    "ambiguous": "NEEDS_REVIEW",
    "no_match": "UNMATCHED",
    "hard_negative": "REJECTED_CONFLICT",
}


def _unique(items, field):
    result = {item[field]: item for item in items}
    if not result or len(result) != len(items):
        raise ValueError(f"missing or duplicate {field}")
    return result


def _conflict(row: dict, source: dict, mapped_id: str) -> str:
    changes = {k for k in IDENTITY if source[k] != row[k]}
    if source["sku_id"] != mapped_id:
        if changes:
            raise ValueError("identifier conflict must preserve the original identity")
        return "identifier"
    if len(changes) != 1 or "brand" in changes:
        raise ValueError("expected exactly one critical conflict")
    if changes != {"components"}:
        return changes.pop()
    before, after = source["components"], row["components"]
    if len(before) > 1 and after == before[:-1]:
        return "missing_association"
    if not after or after[1:] != before[1:] or before[0].keys() != after[0].keys():
        raise ValueError("unrecognized component conflict")
    changed = {k for k in before[0] if before[0][k] != after[0][k]}
    match sorted(changed):
        case ["amount"]:
            return "strength"
        case ["denominatorAmount"]:
            return "denominator"
        case ["ingredientCode"]:
            return "component"
        case _:
            raise ValueError("unrecognized component conflict")


def validate_tables(tables: dict, counts: dict, small: bool) -> None:
    if not small and any(counts[k] < n for k, n in MINIMUM.items()):
        raise ValueError("below WP11 development minima")
    products = _unique(tables["catalog"], "sku_id")
    mappings = {(r["supplier_id"], r["supplier_code"]): r for r in tables["mappings"]}
    if len(mappings) != len(tables["mappings"]) or any(
        it["sku_id"] not in products for it in mappings.values()
    ):
        raise ValueError("invalid supplier mapping")
    revisions = set()
    for offer in tables["offers"]:
        key = (offer["offer_id"], offer["revision"])
        sku = products[offer["sku_id"]]
        if (
            key in revisions
            or sku["pack"]["orderUnit"] != offer["order_unit"]
            or type(offer["price_vnd"]) is not int
            or offer["price_vnd"] < 0
        ):
            raise ValueError("invalid offer revision")
        revisions.add(key)
    members = _unique(tables["membership"], "row_id")
    _unique(tables["membership"], "content_sha256")
    roots = {token("variant", sku_id): sku for sku_id, sku in products.items()}
    seen = set()
    for split, share in zip(SPLITS, (50, 15, 15, 20), strict=True):
        inputs = _unique(tables[f"{split}/inputs"], "row_id")
        labels = _unique(tables[f"{split}/labels"], "row_id")
        if (
            inputs.keys() != labels.keys()
            or len(inputs) * 100 != len(members) * share
            or seen & inputs.keys()
        ):
            raise ValueError("invalid split coverage")
        seen.update(inputs)
        if {r["case_type"] for r in labels.values()} != OUTCOMES.keys() or sum(
            r["case_type"] == "hard_negative" for r in labels.values()
        ) * 4 < len(labels):
            raise ValueError("invalid matching distribution")
        for key, row in inputs.items():
            if (
                row.keys() != INPUT_FIELDS
                or members[key]["split"] != split
                or members[key]["supplier_id"] != row["supplier_id"]
            ):
                raise ValueError("model input field leak or membership mismatch")
            label = labels[key]
            content = encode({k: v for k, v in row.items() if k != "row_id"})
            if hashlib.sha256(content).hexdigest() != members[key]["content_sha256"]:
                raise ValueError("incorrect content fingerprint")
            kind = label["case_type"]
            if label["evidence"] != {
                "input_row": key,
                "sha256": hashlib.sha256(encode(row)).hexdigest(),
            }:
                raise ValueError("incorrect evidence")
            if (
                label["expected_disposition"] != OUTCOMES[kind]
                or label["auto_eligible"] is not (kind == "exact")
                or (kind != "hard_negative" and label["critical_conflicts"] != [])
            ):
                raise ValueError("invalid label")
            target = label["expected_sku_id"]
            if kind in ("exact", "noisy"):
                if (
                    target not in products
                    or not products[target]["active"]
                    or any(
                        products[target][field] != row[field]
                        for field in IDENTITY
                        if field != "components"
                    )
                    or sorted(map(encode, products[target]["components"]))
                    != sorted(map(encode, row["components"]))
                ):
                    raise ValueError("incorrect positive identity")
            elif target is not None:
                raise ValueError("unsafe positive label")
            code = mappings.get((row["supplier_id"], row["supplier_code"]))
            if kind == "exact" and (
                not code
                or not code["active"]
                or not code["verified"]
                or code["sku_id"] != target
            ):
                raise ValueError("invalid exact mapping")
            if kind == "hard_negative":
                source = roots.get(members[key]["derivation_root_id"])
                if (
                    not source
                    or not source["active"]
                    or not code
                    or not code["verified"]
                    or not code["active"]
                    or all(row[k] == products[code["sku_id"]][k] for k in IDENTITY)
                ):
                    raise ValueError("hard negative missing a critical difference")
                if label["critical_conflicts"] != [
                    _conflict(row, source, code["sku_id"])
                ]:
                    raise ValueError("incorrect critical conflict reason")
    if seen != members.keys():
        raise ValueError("unaccounted membership")


def validate_documents(docs: list, ocr: list, members: list) -> None:
    groups = {(m["split"], m["supplier_id"], m["template_group_id"]) for m in members}
    if (
        len(_unique(docs, "document_id")) < 250
        or len(_unique(docs, "sha256")) < 250
        or len(_unique(ocr, "pixel_sha256")) < 300
        or len({d["template_group_id"] for d in docs}) < 20
    ):
        raise ValueError("insufficient distinct documents or pages")
    for doc in docs:
        if (doc["split"], doc["supplier_id"], doc["template_group_id"]) not in groups:
            raise ValueError("document split mismatch")
