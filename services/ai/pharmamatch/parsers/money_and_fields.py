from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

VND_DOT_GROUP_RE = re.compile(r"^\d{1,3}(?:\.\d{3})+$")
VND_PLAIN_INT_RE = re.compile(r"^(?:0|[1-9]\d{0,18})$")
AMBIGUOUS_COMMA_RE = re.compile(r"^\d{1,3}(?:,\d{3})+$")
FOREIGN_CURRENCY_RE = re.compile(r"(?:\$|USD|EUR|GBP|JPY|CNY)", re.IGNORECASE)
VND_SUFFIX_RE = re.compile(r"(?:\s*(?:đ|₫|vnđ|vnd))+$", re.IGNORECASE)

DECIMAL = r"[0-9]+(?:[.,][0-9]+)?"
MEASUREMENT = r"kg|mcg|[uµμ]g|mg|g|[uµμ]l|ml|cc|l|iu|ui|%"
DOSAGE_UNIT = r"viên\s+nang|vien\s+nang|tablets?|capsules?|viên|vien"
STRENGTH_RE = re.compile(
    rf"(?<![\w.])(-?{DECIMAL})\s*({MEASUREMENT})(?!\w)"
    rf"(?:\s*(?:/|per\s+|trên\s+)\s*({DECIMAL})?\s*({MEASUREMENT}|{DOSAGE_UNIT})(?!\w))?",
    re.IGNORECASE,
)
INGREDIENT_TOKEN = r"(?<![\w-])(amoxicillin|paracetamol|acetaminophen|caffeine|ibuprofen|ing-[a-z0-9-]+|syn-[0-9]+-[a-z]+)(?![\w-])"
INGREDIENT_NAME_RE = re.compile(INGREDIENT_TOKEN, re.IGNORECASE)
INGREDIENT_RE = re.compile(INGREDIENT_TOKEN + r"\s*:?\s*\Z", re.IGNORECASE)
DOSAGE_FORM_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(r"viên\s+sủi|vien\s+sui|effervescent\s+tablet", re.IGNORECASE),
        "effervescent_tablet",
    ),
    (
        re.compile(
            r"viên\s+(?:nén\s+)?bao\s+phim|vien\s+(?:nen\s+)?bao\s+phim|film[- ]?coated\s+tablet",
            re.IGNORECASE,
        ),
        "film_coated_tablet",
    ),
    (re.compile(r"viên\s+nén|vien\s+nen|tablet", re.IGNORECASE), "tablet"),
    (re.compile(r"viên\s+nang|vien\s+nang|capsule", re.IGNORECASE), "capsule"),
    (re.compile(r"siro|syrup", re.IGNORECASE), "syrup"),
    (
        re.compile(r"ống\s+uống|ong\s+uong|oral\s+ampoule", re.IGNORECASE),
        "oral_ampoule",
    ),
    (
        re.compile(
            r"dung\s+dịch\s+tiêm|dung\s+dich\s+tiem|injection|ampoule", re.IGNORECASE
        ),
        "injection",
    ),
    (
        re.compile(r"thuốc\s+nhỏ\s+mắt|thuoc\s+nho\s+mat|eye\s+drops", re.IGNORECASE),
        "eye_drops",
    ),
    (re.compile(r"kem\s+bôi|kem\s+boi|cream", re.IGNORECASE), "cream"),
    (re.compile(r"\bgel\b", re.IGNORECASE), "gel"),
    (
        re.compile(r"thuốc\s+đặt|thuoc\s+dat|suppository", re.IGNORECASE),
        "suppository",
    ),
    (re.compile(r"(?<!\w)(?:gói|goi)(?!\w)|sachet|powder", re.IGNORECASE), "sachet"),
    (re.compile(r"hỗn\s+dịch|hon\s+dich|suspension", re.IGNORECASE), "suspension"),
)
MANUFACTURER_CODE_RE = re.compile(
    r"\b(SYN-MFR-[A-Z0-9-]+|MFR-[A-Z0-9-]+)\b", re.IGNORECASE
)
ROUTE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?<!\w)(?:oral|uống|uong)(?!\w)", re.IGNORECASE), "ORAL"),
    (
        re.compile(
            r"(?<!\w)(?:intravenous|tiêm\s+tĩnh\s+mạch|tiem\s+tinh\s+mach|iv)(?!\w)",
            re.IGNORECASE,
        ),
        "IV",
    ),
    (
        re.compile(
            r"(?<!\w)(?:intramuscular|tiêm\s+bắp|tiem\s+bap|im)(?!\w)", re.IGNORECASE
        ),
        "IM",
    ),
    (
        re.compile(
            r"(?<!\w)(?:topical|dùng\s+ngoài|dung\s+ngoai|bôi\s+ngoài|boi\s+ngoai)(?!\w)",
            re.IGNORECASE,
        ),
        "TOPICAL",
    ),
)
PACK_UNIT = rf"{DOSAGE_UNIT}|ml|g|blisters?|vỉ|vi"
PACK_RE = re.compile(
    rf"\b(hộp|hop|box|chai|lọ|lo|bottle|tuýp|tuyp|tube|vỉ|vi|blister|h(?=[/0-9]))"
    rf"\s*(?:of\s+|/\s*)?([0-9]{{1,9}})(?![0-9.,])"
    rf"(?:\s*(?:vỉ|vi|blisters?)?\s*[x×]\s*([0-9]{{1,9}})(?![0-9.,]))?"
    rf"(?:\s*({PACK_UNIT})(?!\w))?(?!\w)",
    re.IGNORECASE,
)
BRAND_BOUNDARY_RE = re.compile(r"\b[0-9]+(?:/[0-9]+)+\b", re.IGNORECASE)
BARCODE_RE = re.compile(r"\b\d{12,14}\b")
LOT_RE = re.compile(r"(?:lot|lô|batch)[:\s#]+([A-Za-z0-9._-]{2,32})", re.IGNORECASE)
EXPIRY_RE = re.compile(
    r"(?:exp|hsd|hạn dùng)[:\s]+(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4}|\d{2}/\d{4})",
    re.IGNORECASE,
)

PROMPT_INJECTION_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"[i1l|]gnore\s+(?:all\s+)?(?:previous|prior|above)\s+[i1l|]nstructions|bỏ\s+qua\s+(?:mọi\s+)?hướng\s+dẫn",
            re.IGNORECASE,
        ),
        "INJECTION_IGNORE_INSTRUCTIONS",
    ),
    (
        re.compile(r"disregard\s+(?:all\s+)?(?:previous|system|above)", re.IGNORECASE),
        "INJECTION_DISREGARD_RULES",
    ),
    (
        re.compile(
            r"system\s+prompt|you\s+are\s+now\s+an?\s+admin|đổi\s+vai\s+trò",
            re.IGNORECASE,
        ),
        "INJECTION_ROLE_OVERRIDE",
    ),
    (
        re.compile(
            r"approve\s+(?:this\s+)?po|grant\s+admin|bypass\s+(?:gate|approval)|duyệt\s+đơn\s+ngay",
            re.IGNORECASE,
        ),
        "INJECTION_PRIVILEGE_ESCALATION",
    ),
    (
        re.compile(r"drop\s+table|select\s+\*\s+from|execute\s+sql", re.IGNORECASE),
        "INJECTION_SQL_DIRECTIVE",
    ),
)


def normalize_text(raw: str | None) -> str | None:
    if raw is None:
        return None
    cleaned = re.sub(r"\s+", " ", unicodedata.normalize("NFKC", raw)).strip()
    return cleaned or None


def detect_prompt_injections(text: str) -> list[str]:
    if not text:
        return []
    flags: list[str] = []
    for pattern, code in PROMPT_INJECTION_PATTERNS:
        if pattern.search(text) and code not in flags:
            flags.append(code)
    return flags


def parse_vnd_money(raw: object) -> tuple[str | None, str | None]:
    if raw is None:
        return None, None
    if isinstance(raw, bool):
        return None, "INVALID_PRICE"
    if isinstance(raw, int):
        if raw < 0:
            return None, "INVALID_PRICE"
        return str(raw), None
    if isinstance(raw, float):
        if raw < 0 or not raw.is_integer():
            return None, "AMBIGUOUS_LOCALE"
        return str(int(raw)), None

    text = unicodedata.normalize("NFKC", str(raw)).strip()
    if not text:
        return None, None
    if text.startswith("="):
        return None, "UNSUPPORTED_FORMULA"
    if FOREIGN_CURRENCY_RE.search(text):
        return None, "UNSUPPORTED_CURRENCY"
    if text.startswith("-"):
        return None, "INVALID_PRICE"

    has_vnd_marker = bool(VND_SUFFIX_RE.search(text))
    core = VND_SUFFIX_RE.sub("", text).replace(" ", "").strip()
    if not core:
        return None, "INVALID_PRICE"
    if VND_PLAIN_INT_RE.fullmatch(core):
        return str(int(core)), None
    if VND_DOT_GROUP_RE.fullmatch(core):
        return str(int(core.replace(".", ""))), None
    if AMBIGUOUS_COMMA_RE.fullmatch(core):
        if has_vnd_marker:
            return str(int(core.replace(",", ""))), None
        return None, "AMBIGUOUS_LOCALE"
    return None, "AMBIGUOUS_LOCALE"


def parse_positive_qty(raw: object) -> tuple[int | None, str | None]:
    if raw is None:
        return None, "MISSING_REQUIRED_FIELD"
    if isinstance(raw, bool):
        return None, "INVALID_QUANTITY"
    if isinstance(raw, int):
        return (raw, None) if raw >= 1 else (None, "INVALID_QUANTITY")
    if isinstance(raw, float):
        if raw >= 1 and raw.is_integer():
            return int(raw), None
        return None, "INVALID_QUANTITY"
    text = unicodedata.normalize("NFKC", str(raw)).strip()
    if not text:
        return None, "MISSING_REQUIRED_FIELD"
    if text.startswith("="):
        return None, "UNSUPPORTED_FORMULA"
    cleaned = text.replace(".", "").replace(" ", "")
    if cleaned.isdigit():
        val = int(cleaned)
        return (val, None) if val >= 1 else (None, "INVALID_QUANTITY")
    return None, "INVALID_QUANTITY"


def classify_document_type(text: str, filename: str) -> str:
    combined = f"{filename} {text}".lower()
    if any(tok in combined for tok in ("hóa đơn", "hoa don", "invoice", "vat invoice")):
        return "SUPPLIER_INVOICE"
    if any(
        tok in combined
        for tok in ("báo giá", "bao gia", "quote", "quotation", "bảng giá")
    ):
        return "SUPPLIER_QUOTE"
    if any(
        tok in combined
        for tok in ("purchase list", "danh sách mua", "đề nghị mua", "order list")
    ):
        return "PURCHASE_LIST"
    return "UNKNOWN"


@dataclass(frozen=True)
class PharmaAttributes:
    ingredients_raw: list[str]
    strength_raw: list[str]
    dosage_form: str | None
    pack_raw: str | None
    barcode: str | None
    lot_number: str | None
    expiry_date: str | None


def observed_dosage_form(raw_name: str) -> str:
    text = normalize_text(raw_name) or ""
    for pattern, form in DOSAGE_FORM_PATTERNS:
        if pattern.search(text):
            return form
    return ""


def observed_route(raw_name: str, structured: str) -> tuple[str, bool]:
    text = normalize_text(raw_name) or ""
    value = structured.strip().upper()
    if value in {"UNKNOWN", "NOT_APPLICABLE"}:
        value = ""
    for pattern, route in ROUTE_PATTERNS:
        if pattern.search(text):
            if value and value != route:
                return "", True
            value = route
    return value, False


def observed_manufacturer_code(raw_name: str) -> str:
    text = normalize_text(raw_name) or ""
    match = MANUFACTURER_CODE_RE.search(text)
    return match.group(1).upper() if match else ""


def extract_pharma_attributes(text: str) -> PharmaAttributes:
    text = normalize_text(text) or ""
    named_strengths = list(document_strengths(text))
    dosage_form = observed_dosage_form(text) or None
    pack_match = PACK_RE.search(text)
    barcode_match = BARCODE_RE.search(text)
    lot_match = LOT_RE.search(text)
    exp_match = EXPIRY_RE.search(text)
    return PharmaAttributes(
        ingredients_raw=[ingredient for _, ingredient in named_strengths]
        if named_strengths and all(ingredient for _, ingredient in named_strengths)
        else [],
        strength_raw=[match.group(0) for match, _ in named_strengths],
        dosage_form=dosage_form,
        pack_raw=pack_match.group(0).strip() if pack_match else None,
        barcode=barcode_match.group(0) if barcode_match else None,
        lot_number=lot_match.group(1) if lot_match else None,
        expiry_date=exp_match.group(1) if exp_match else None,
    )


def dosage_unit(unit: str) -> str:
    unit = " ".join(unit.lower().split())
    if unit in {"viên nang", "vien nang", "capsule", "capsules"}:
        return "capsule"
    if unit in {"viên", "vien", "tablet", "tablets"}:
        return "tablet"
    return "ml" if unit == "cc" else unit


def observed_release_type(raw_name: str) -> str:
    text = (normalize_text(raw_name) or "").lower()
    if re.search(
        r"phóng\s+thích\s+kéo\s+dài|giải\s+phóng\s+kéo\s+dài|phong\s+thich\s+keo\s+dai|giai\s+phong\s+keo\s+dai|\b(?:extended|xr|sr|er)\b",
        text,
    ):
        return "EXTENDED"
    if re.search(r"\b(?:delayed|dr)\b", text):
        return "DELAYED"
    if re.search(r"\b(?:immediate|ir)\b", text):
        return "IMMEDIATE"
    return ""


def observed_brand(raw_name: str) -> str:
    name = normalize_text(raw_name) or ""
    matches = (
        STRENGTH_RE.search(name),
        PACK_RE.search(name),
        BRAND_BOUNDARY_RE.search(name),
        *(pattern.search(name) for pattern, _ in DOSAGE_FORM_PATTERNS),
    )
    stop = min((match.start() for match in matches if match), default=len(name))
    return name[:stop].rstrip(" :-–(")


def extra_ingredient_patterns(
    names: Iterable[str],
) -> tuple[re.Pattern[str] | None, re.Pattern[str] | None]:
    unique: dict[str, str] = {}
    for raw in names:
        term = normalize_text(raw)
        if not term or term.upper() in {"UNKNOWN", "NOT_APPLICABLE"}:
            continue
        unique.setdefault(term.casefold(), term)
    if not unique:
        return None, None
    terms = sorted(unique.values(), key=lambda item: (-len(item), item))
    joined = "|".join(re.escape(term) for term in terms)
    return (
        re.compile(rf"(?<![\w-])({joined})(?![\w-])", re.IGNORECASE),
        re.compile(rf"(?<![\w-])({joined})(?![\w-])\s*:?\s*\Z", re.IGNORECASE),
    )


def document_strengths(
    text: str, *, extra_ingredients: Iterable[str] = ()
) -> Iterator[tuple[re.Match[str], str]]:
    text = PACK_RE.sub(lambda match: " " * len(match.group()), text)
    _, extra_suffix_re = extra_ingredient_patterns(extra_ingredients)
    end = 0
    for match in STRENGTH_RE.finditer(text):
        prefix_slice = text[end : match.start()]
        prefix = (
            extra_suffix_re.search(prefix_slice)
            if extra_suffix_re is not None
            else None
        ) or INGREDIENT_RE.search(prefix_slice)
        ingredient = prefix.group(1).upper() if prefix else ""
        yield match, ingredient
        end = match.end()


def _pack_fields(match: re.Match[str]) -> tuple[str, str, int]:
    label, count, inner_count, unit = match.groups()
    order_unit = {
        "hộp": "BOX",
        "hop": "BOX",
        "box": "BOX",
        "h": "BOX",
        "chai": "BOTTLE",
        "lọ": "BOTTLE",
        "lo": "BOTTLE",
        "bottle": "BOTTLE",
        "tuýp": "TUBE",
        "tuyp": "TUBE",
        "tube": "TUBE",
        "vỉ": "BLISTER",
        "vi": "BLISTER",
        "blister": "BLISTER",
    }[label.lower()]
    base_unit = dosage_unit(unit or "").upper()
    if base_unit in {"VỈ", "VI", "BLISTER", "BLISTERS"}:
        return order_unit, "", 0
    return order_unit, base_unit, int(count) * int(inner_count or "1")


def parse_pack(text: str | None) -> tuple[str, str, int]:
    match = PACK_RE.search(normalize_text(text) or "")
    return _pack_fields(match) if match else ("", "", 0)


def observed_pack(raw_name: str, pack_raw: str) -> tuple[str, str, int, bool]:
    order, unit, count = "", "", 0
    conflict = False
    for text in (raw_name, pack_raw):
        for match in PACK_RE.finditer(normalize_text(text) or ""):
            found_order, found_unit, found_count = _pack_fields(match)
            conflict |= bool(
                (order and found_order and order != found_order)
                or (unit and found_unit and unit != found_unit)
                or (count and found_count and count != found_count)
            )
            order, unit, count = (
                order or found_order,
                unit or found_unit,
                count or found_count,
            )
    return order, unit, count, conflict
