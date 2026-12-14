import hashlib
import json
import unicodedata
from collections import Counter
from copy import deepcopy

from .groups import SPLITS, components

SEED = "pharmamatch-development-v1"
BLOCKS = ("train",) * 10 + ("calibration",) * 3 + ("validation",) * 3 + ("test",) * 4
IDENTITY = (
    "brand",
    "manufacturer",
    "components",
    "dosage_form",
    "route",
    "release_type",
    "pack",
)


def encode(row: dict) -> bytes:
    return (
        json.dumps(
            row,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
        + "\n"
    ).encode()


def token(*parts) -> str:
    return hashlib.sha256(encode([SEED, *parts])).hexdigest()[:16]


def pack(size: int, order_unit: str = "BOX") -> dict:
    return {
        "orderUnit": order_unit,
        "baseUnit": "TABLET",
        "baseUnitsPerOrderPack": size,
        "levels": [
            {"unit": order_unit, "count": size // 10, "child": "BLISTER"},
            {"unit": "BLISTER", "count": 10, "child": "TABLET"},
        ],
    }


def product(block: int, i: int) -> dict:
    family = block * 25 + i // 10
    slot = i % 10
    names = (
        "Lumo",
        "Vexa",
        "Neri",
        "Elon",
        "Pavo",
        "Zemi",
        "Bora",
        "Vale",
        "Leri",
        "Timo",
    )
    brand = f"SYN {names[family % 10]} {family:03}"
    specs = [("A", "500" if slot % 2 == 0 else "650")]
    if slot in {0, 1, 5, 6, 8}:
        specs.append(("B", "65"))
    return {
        "sku_id": f"SYN-{token('sku', block, i).upper()}",
        "product_family_id": f"FAM-{family:03}",
        "brand": brand,
        "manufacturer": f"SYN-MFR-{block:02}-{slot // 5}",
        "components": [
            {
                "ingredientCode": f"SYN-{family:03}-{k}",
                "amount": amount,
                "unit": "mg",
                "denominatorAmount": "1",
                "denominatorUnit": "tablet",
            }
            for k, amount in specs
        ],
        "dosage_form": "FILM_COATED_TABLET" if slot in {4, 5} else "TABLET",
        "route": "ORAL" if slot != 7 else "SUBLINGUAL",
        "release_type": "EXTENDED" if slot in {3, 8} else "IMMEDIATE",
        "pack": pack([100, 200, 50][slot % 3], "CASE" if slot == 4 else "BOX"),
        "active": slot != 9,
    }


def mapping(block: int, i: int, side: int, sku: dict) -> dict:
    return {
        "sku_id": sku["sku_id"],
        "supplier_id": f"SUP-{block:02}-{side}",
        "supplier_code": f"SX-{token('code', block, side, i).upper()}",
        "verified": i % 10 != 8,
        "active": sku["active"],
    }


def offer_revisions(item: dict, i: int) -> list[dict]:
    base = {
        "offer_id": token("offer", item["supplier_id"], item["sku_id"]),
        "revision": 1,
        "supplier_id": item["supplier_id"],
        "sku_id": item["sku_id"],
        "price_vnd": 50000 + (i * 357) % 80000,
        "currency": "VND",
        "price_basis": ("NET", "GROSS", "UNKNOWN")[i % 3],
        "order_unit": "CASE" if i % 10 == 4 else "BOX",
        "moq": 1 + i % 8,
        "available_packs": None if i % 5 == 0 else 80 + i,
        "valid_from": "2026-01-01",
        "valid_until": "2026-06-30" if i % 7 == 0 else "2026-12-31",
    }
    rows = [base]
    if i % 5 == 0:
        rows.append(
            {
                **base,
                "revision": 2,
                "price_vnd": base["price_vnd"] + 1500,
                "valid_from": "2026-08-01",
                "valid_until": "2026-09-30" if i % 2 else "2026-12-31",
            }
        )
    return rows


def plain(s: str) -> str:
    return "".join(
        ch for ch in unicodedata.normalize("NFD", s) if not unicodedata.combining(ch)
    )


def example(
    block: int,
    j: int,
    products: list[dict],
    codes: dict,
    exact_pool: list[int],
    small: bool,
) -> tuple[dict, dict, dict]:
    kind = (
        (
            "hard_negative",
            "hard_negative",
            "ambiguous",
            "no_match",
            "exact",
            "exact",
            "noisy",
            "noisy",
        )[j % 8]
        if small
        else (
            "hard_negative"
            if j < 150
            else "ambiguous"
            if j < 180
            else "no_match"
            if j < 210
            else "exact"
            if j < 400
            else "noisy"
        )
    )
    index = j * 17 + block
    i = (
        exact_pool[index % len(exact_pool)]
        if kind == "exact"
        else index % len(products)
    )
    if i % 10 == 9:
        i -= i % 10
    if kind == "hard_negative" and (j % 10 == 9 or i % 10 == 8):
        i -= i % 10
    side = (j // 3) % 2
    sku = products[i]
    source = codes[i, side]
    row_id = token("row", block, j)
    attrs = deepcopy({k: sku[k] for k in IDENTITY})
    code = source["supplier_code"]
    expected = sku["sku_id"]
    conflict = []
    noise = "clean"
    disposition = "AUTO_MATCHED"
    if kind == "hard_negative":
        expected = None
        disposition = "REJECTED_CONFLICT"
        reason = (
            "strength",
            "denominator",
            "manufacturer",
            "pack",
            "release_type",
            "dosage_form",
            "route",
            "component",
            "identifier",
            "missing_association",
        )[j % 10]
        conflict.append(reason)
        match reason:
            case "strength":
                attrs["components"][0]["amount"] = "550"
            case "denominator":
                attrs["components"][0]["denominatorAmount"] = "2"
            case "manufacturer":
                attrs["manufacturer"] += "-OTHER"
            case "pack":
                attrs["pack"] = pack(70)
            case "release_type":
                attrs["release_type"] = "DELAYED"
            case "dosage_form":
                attrs["dosage_form"] = "CHEWABLE_TABLET"
            case "route":
                attrs["route"] = "BUCCAL"
            case "component":
                attrs["components"][0]["ingredientCode"] += "-OTHER"
            case "identifier":
                code = codes[i - i % 10 + (1 if i % 10 == 0 else 0), side][
                    "supplier_code"
                ]
            case "missing_association":
                attrs["components"].pop()
    elif kind == "ambiguous":
        expected = None
        disposition = "NEEDS_REVIEW"
        field = ("pack", "manufacturer", "release_type")[j % 3]
        noise = f"missing_{field}"
        attrs[field] = None
        code = None
    elif kind == "no_match":
        attrs["brand"] = f"SYN Unlisted {token('absent', block, j)[:6]}"
        attrs["components"][0]["ingredientCode"] += "-NEW"
        expected = None
        disposition = "UNMATCHED"
        code = None
    elif kind == "noisy":
        disposition = "NEEDS_REVIEW"
        code = None
        noise = (
            "accent_loss",
            "typo",
            "ocr",
            "abbreviation",
            "reordered",
            "retired_code",
        )[j % 6]
        if noise == "reordered":
            if len(attrs["components"]) > 1:
                attrs["components"].reverse()
            else:
                noise = "typo"
        if noise == "retired_code" and not small:
            code = codes[i - i % 10 + 9, side]["supplier_code"]
    language = "vi" if (j + block) % 3 or noise == "accent_loss" else "en"
    heading = "Viên nén" if language == "vi" else "Tablet"
    strength = "+".join(
        f"{c['amount']}mg/{c['denominatorAmount']}" for c in attrs["components"]
    )
    desc = f"{attrs['brand']} {heading} {strength}"
    if noise == "accent_loss":
        desc = plain(desc)
    if noise == "abbreviation":
        desc = desc.replace(heading, "Tab")
    if noise == "typo":
        desc = desc.replace("SYN ", "SY N ")
    if noise == "ocr":
        desc = desc.replace("0", "O")
    row = {
        "row_id": row_id,
        "supplier_id": source["supplier_id"],
        "supplier_code": code,
        "description": desc,
        **attrs,
    }
    label = {
        "row_id": row_id,
        "label_id": token("label", row_id),
        "revision": 1,
        "expected_sku_id": expected,
        "expected_disposition": disposition,
        "auto_eligible": kind == "exact",
        "case_type": kind,
        "noise": noise,
        "language": language,
        "critical_conflicts": conflict,
        "evidence": {
            "input_row": row_id,
            "sha256": hashlib.sha256(encode(row)).hexdigest(),
        },
    }
    member = {
        "row_id": row_id,
        "product_family_id": sku["product_family_id"],
        "supplier_id": row["supplier_id"],
        "supplier_group_id": row["supplier_id"],
        "layout_template_id": f"layout-{block}-{side}",
        "template_group_id": f"layout-{block}",
        "document_group_id": token("doc-rows", block, j // 12),
        "content_sha256": hashlib.sha256(
            encode({k: v for k, v in row.items() if k != "row_id"})
        ).hexdigest(),
        "near_duplicate_id": token("similar", plain(desc).lower().replace(" ", "")),
        "derivation_root_id": token("variant", sku["sku_id"]),
        "split": BLOCKS[block],
    }
    return row, label, member


def corpus(small: bool) -> tuple[dict, dict]:
    from .scenarios import scenarios

    tables = {"catalog": [], "mappings": [], "offers": [], "membership": []}
    for split in SPLITS:
        for kind in ("inputs", "labels", "copilot", "workflows"):
            tables[f"{split}/{kind}"] = []
    for block, split in enumerate(BLOCKS):
        products = [product(block, i) for i in range(4 if small else 250)]
        tables["catalog"].extend(products)
        codes = {}
        for i, sku in enumerate(products):
            for side in (0, 1):
                item = mapping(block, i, side, sku)
                codes[i, side] = item
                tables["mappings"].append(item)
                tables["offers"].extend(offer_revisions(item, i))
        exact_pool = [
            i
            for i, sku in enumerate(products)
            if sku["active"] and all(codes[i, side]["verified"] for side in (0, 1))
        ]
        for j in sorted(
            range(8 if small else 600), key=lambda j: token("order", block, j)
        ):
            row, label, member = example(block, j, products, codes, exact_pool, small)
            tables[f"{split}/inputs"].append(row)
            tables[f"{split}/labels"].append(label)
            tables["membership"].append(member)
        chats, flows = scenarios(block, products[0], codes[0, 0]["supplier_id"])
        tables[f"{split}/copilot"].extend(chats[:1] if small else chats)
        tables[f"{split}/workflows"].extend(flows[:1] if small else flows)
    ids = components(tables["membership"])
    for row in tables["membership"]:
        row["component_id"] = ids[row["row_id"]]
    cases = Counter(r["case_type"] for s in SPLITS for r in tables[f"{s}/labels"])
    counts = {
        "matching": len(ids),
        "components": len(set(ids.values())),
        "skus": len({v["sku_id"] for v in tables["catalog"]}),
        "families": len({v["product_family_id"] for v in tables["catalog"]}),
        "suppliers": len({v["supplier_id"] for v in tables["mappings"]}),
        "offers": len({v["offer_id"] for v in tables["offers"]}),
        "offer_revisions": len(tables["offers"]),
        "copilot": sum(len(tables[f"{s}/copilot"]) for s in SPLITS),
        "workflows": sum(len(tables[f"{s}/workflows"]) for s in SPLITS),
        **cases,
    }
    return tables, counts
