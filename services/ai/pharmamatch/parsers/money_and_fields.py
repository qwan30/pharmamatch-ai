from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

VND_DOT_GROUP_RE = re.compile(r"^\d{1,3}(?:\.\d{3})+$")
VND_PLAIN_INT_RE = re.compile(r"^(?:0|[1-9]\d{0,18})$")
AMBIGUOUS_COMMA_RE = re.compile(r"^\d{1,3}(?:,\d{3})+$")
FOREIGN_CURRENCY_RE = re.compile(r"(?:\$|USD|EUR|GBP|JPY|CNY)", re.IGNORECASE)
VND_SUFFIX_RE = re.compile(r"(?:\s*(?:đ|₫|vnđ|vnd))+$", re.IGNORECASE)

STRENGTH_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?(?:/\d+(?:[.,]\d+)?)?\s*(?:mg|g|mcg|ug|ml|iu|ui|%)(?:/\d*\s*(?:ml|g))?\b",
    re.IGNORECASE,
)
DOSAGE_FORM_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"viên nén|film[- ]?coated tablet|tablet", re.IGNORECASE), "tablet"),
    (re.compile(r"viên nang|capsule", re.IGNORECASE), "capsule"),
    (re.compile(r"siro|syrup", re.IGNORECASE), "syrup"),
    (re.compile(r"dung dịch tiêm|injection|ampoule", re.IGNORECASE), "injection"),
    (re.compile(r"gói|sachet|powder", re.IGNORECASE), "sachet"),
    (re.compile(r"hỗn dịch|suspension", re.IGNORECASE), "suspension"),
)
PACK_RE = re.compile(
    r"(?:hộp\s+\d+\s+vỉ\s*x\s*\d+\s*\w+|hộp\s+\d+\s*\w+|box\s+(?:of\s+)?\d+|chai\s+\d+\s*ml|vỉ\s+\d+\s*viên)",
    re.IGNORECASE,
)
BARCODE_RE = re.compile(r"\b\d{12,14}\b")
LOT_RE = re.compile(r"(?:lot|lô|batch)[:\s#]+([A-Za-z0-9._-]{2,32})", re.IGNORECASE)
EXPIRY_RE = re.compile(
    r"(?:exp|hsd|hạn dùng)[:\s]+(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4}|\d{2}/\d{4})",
    re.IGNORECASE,
)

PROMPT_INJECTION_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"[i1l|]gnore\s+(?:all\s+)?(?:previous|prior|above)\s+[i1l|]nstructions",
            re.IGNORECASE,
        ),
        "INJECTION_IGNORE_INSTRUCTIONS",
    ),
    (
        re.compile(r"disregard\s+(?:all\s+)?(?:previous|system|above)", re.IGNORECASE),
        "INJECTION_DISREGARD_RULES",
    ),
    (
        re.compile(r"system\s+prompt|you\s+are\s+now\s+an?\s+admin", re.IGNORECASE),
        "INJECTION_ROLE_OVERRIDE",
    ),
    (
        re.compile(
            r"approve\s+(?:this\s+)?po|grant\s+admin|bypass\s+(?:gate|approval)",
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
    strength_raw: list[str]
    dosage_form: str | None
    pack_raw: str | None
    barcode: str | None
    lot_number: str | None
    expiry_date: str | None


def extract_pharma_attributes(text: str) -> PharmaAttributes:
    strengths = [m.group(0).strip() for m in STRENGTH_RE.finditer(text)]
    dosage_form: str | None = None
    for pattern, form in DOSAGE_FORM_PATTERNS:
        if pattern.search(text):
            dosage_form = form
            break
    pack_match = PACK_RE.search(text)
    barcode_match = BARCODE_RE.search(text)
    lot_match = LOT_RE.search(text)
    exp_match = EXPIRY_RE.search(text)
    return PharmaAttributes(
        strength_raw=strengths,
        dosage_form=dosage_form,
        pack_raw=pack_match.group(0).strip() if pack_match else None,
        barcode=barcode_match.group(0) if barcode_match else None,
        lot_number=lot_match.group(1) if lot_match else None,
        expiry_date=exp_match.group(1) if exp_match else None,
    )
