from hashlib import sha256
from itertools import combinations

SPLITS = ("train", "calibration", "validation", "test")
AXES = (
    "product_family_id",
    "supplier_id",
    "supplier_group_id",
    "layout_template_id",
    "template_group_id",
    "document_group_id",
    "content_sha256",
    "near_duplicate_id",
    "derivation_root_id",
)


def _key(row: dict, axis: str) -> str:
    val = row.get(axis)
    if not isinstance(val, str) or val.strip().casefold() in {
        "",
        "unknown",
        "null",
        "none",
        "n/a",
    }:
        raise ValueError(f"missing {axis}")
    return val.strip()


def components(rows: list[dict]) -> dict[str, str]:
    """Union the complete graph, including abstentions, before filtering decisions."""
    parent: dict[str, str] = {}
    seen: dict[tuple[str, str], str] = {}
    groups = {key: set() for key in SPLITS}

    def find(k: str) -> str:
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    for row in rows:
        row_id = _key(row, "row_id")
        split = _key(row, "split")
        if split not in groups:
            raise ValueError("invalid split")
        if row_id in parent:
            raise ValueError("duplicate row_id")
        parent[row_id] = row_id
        for axis in AXES:
            key = (axis, _key(row, axis))
            groups[split].add(key)
            a, b = find(seen.setdefault(key, row_id)), find(row_id)
            if a != b:
                parent[max(a, b)] = min(a, b)
    for left, right in combinations(SPLITS, 2):
        overlap = groups[left] & groups[right]
        if overlap:
            raise ValueError(f"split overlap {left}/{right}: {min(overlap)[0]}")
    members: dict[str, list[str]] = {}
    for k in parent:
        members.setdefault(find(k), []).append(k)
    ids = {
        root: sha256(
            b"".join(
                len(v.encode()).to_bytes(4, "big") + v.encode() for v in sorted(values)
            )
        ).hexdigest()
        for root, values in members.items()
    }
    return {k: ids[find(k)] for k in parent}


def independent_counts(
    rows: list[dict], calibrated_errors: dict[str, bool]
) -> tuple[int, int]:
    ids = components(rows)
    errors: dict[str, bool] = {}
    for key, value in calibrated_errors.items():
        if key not in ids or type(value) is not bool:
            raise ValueError("invalid calibrated decision")
        group = ids[key]
        errors[group] = errors.get(group, False) or value
    return len(errors), sum(errors.values())
