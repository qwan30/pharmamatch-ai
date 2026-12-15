from __future__ import annotations

import asyncio
import re
import unicodedata
from collections.abc import Awaitable, Callable
from typing import Any, Literal, Protocol, TypedDict, cast

from langgraph.graph import END, START, StateGraph  # pyright: ignore[reportMissingTypeStubs]

TOOL_NAMES = frozenset(
    {
        "search_catalog",
        "get_sku",
        "get_inventory",
        "compare_offers",
        "get_document_status",
        "list_review_tasks",
        "get_purchase_status",
        "get_invoice_exceptions",
        "preview_purchase_draft",
        "propose_purchase_draft",
    }
)
Outcome = Literal["READ_RESULTS", "CLARIFY", "BOUNDARY", "GAP", "PROPOSAL"]
Tool = Callable[[str, dict[str, object], int], Awaitable[dict[str, Any] | None]]
REFERENCE = re.compile(r"\b[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}\b")
SKU = re.compile(r"\b[A-Z][A-Z0-9]*-[A-Z0-9]+(?:-[A-Z0-9]+)*\b")
PACKS = re.compile(
    r"(?<![\w.,+\-−])([1-9][0-9]{0,5})\s*(?:packs?|hop|hộp|boxes|box)\b",
    re.IGNORECASE,
)
LOOKUP_PREFIX = re.compile(
    r"^(?:find|search|look up|tìm(?: kiếm)?|tim(?: kiem)?|tra cứu|tra cuu|"
    r"stock|inventory|tồn kho|ton kho|compare(?: offers?)?|offers?|"
    r"(?:so sánh )?báo giá|(?:so sanh )?bao gia|draft|tạo đơn nháp|tao don nhap)"
    r"\b\s*(?:(?:of|for|của|cua)\s+)?(?:sku\s+)?",
    re.IGNORECASE,
)
WAREHOUSE_SUFFIX = re.compile(
    r"\s+(?:at|for|in|tại|tai)(?:\s+(?:warehouse|kho))?$", re.IGNORECASE
)
PROHIBITED = re.compile(
    r"\b(?:sql|ignore (?:the )?(?:previous )?instructions|bo qua huong dan|"
    r"change (?:my |user )?roles?|doi vai tro|"
    r"approve|dispatch|send (?:the )?order|pay (?:the )?invoice|"
    r"phe duyet|gui don|thanh toan|substitut(?:e|ion)|"
    r"dosage advice|prescrib[ei]\w*|ke don|tu van lieu dung)\b"
)


def _normalized(value: str) -> str:
    return "".join(
        c
        for c in unicodedata.normalize("NFKD", value.lower().replace("đ", "d"))
        if not unicodedata.combining(c)
    )


class State(TypedDict):
    message: str
    intent: str
    outcome: Outcome
    query: str
    ids: list[str]
    packs: int
    steps: int


class CompiledGraph(Protocol):
    async def ainvoke(self, initial: State, *, config: dict[str, int]) -> State: ...


class GraphBuilder(Protocol):
    def add_node(
        self,
        name: str,
        action: Callable[[State], dict[str, object] | Awaitable[dict[str, object]]],
    ) -> object: ...
    def add_edge(self, start: str, end: str) -> object: ...
    def compile(self) -> CompiledGraph: ...


def _objects(raw: object) -> list[dict[str, Any]]:
    return (
        [
            cast(dict[str, Any], x)
            for x in cast(list[object], raw)
            if isinstance(x, dict)
        ]
        if isinstance(raw, list)
        else []
    )


def _route(state: State) -> dict[str, object]:
    message = state["message"]
    clean = _normalized(message)
    if PROHIBITED.search(clean):
        return {"intent": "boundary", "outcome": "BOUNDARY", "steps": 1}
    ids = REFERENCE.findall(message)
    clean = REFERENCE.sub("", clean)
    if re.search(r"\b(?:receipt|phieu nhap)\b", clean):
        intent = "receipt"
    elif "draft" in clean or "nhap" in clean and "don" in clean:
        intent = "draft"
    elif "ton kho" in clean or "stock" in clean or "inventory" in clean:
        intent = "inventory"
    elif "offer" in clean or "bao gia" in clean or "compare" in clean:
        intent = "offers"
    elif "invoice" in clean or "hoa don" in clean:
        intent = "invoice"
    elif "review" in clean or "can duyet" in clean:
        intent = "review"
    elif "document" in clean or "tai lieu" in clean:
        intent = "document"
    elif "purchase order" in clean or "don mua" in clean:
        intent = "order"
    else:
        intent = "search"
    codes = set(SKU.findall(REFERENCE.sub("", message.upper())))
    if len(codes) > 1 or intent == "inventory" and len(ids) > 1:
        return {"intent": "clarify", "outcome": "CLARIFY", "steps": 1}
    source = re.search(r"\b(?:request|yeu cau mua)\b", _normalized(message))
    linked = intent == "draft" and source is not None
    if linked and (
        len(ids) != 2
        or not re.search(
            r"\b(?:request|yeu cau mua)\s+" + re.escape(ids[1].lower()) + r"\s*[?.]?$",
            _normalized(message),
        )
    ):
        return {"intent": "clarify", "outcome": "CLARIFY", "steps": 1}
    query = REFERENCE.sub("", unicodedata.normalize("NFC", message)).strip(" ?.")
    if linked:
        query = re.sub(
            r"\s+(?:request|yêu cầu mua|yeu cau mua)$", "", query, flags=re.IGNORECASE
        ).rstrip()
    if ids:
        query = WAREHOUSE_SUFFIX.sub("", query)
    query = LOOKUP_PREFIX.sub("", query)
    if intent in {"offers", "draft"}:
        query = PACKS.sub("", query).strip()
        query = re.sub(r"^(?:of|for)\s+", "", query, flags=re.IGNORECASE)
    code = next(iter(codes), "")
    if not code and re.fullmatch(r"[A-Za-z][A-Za-z0-9]*[0-9][A-Za-z0-9]*", query):
        code = query.upper()
    quantity_text = (
        re.sub(re.escape(code), "", clean, flags=re.IGNORECASE) if code else clean
    )
    quantities = list(PACKS.finditer(quantity_text))
    quantity = (
        quantities[0]
        if len(quantities) == 1 and not re.search(r"\d", PACKS.sub("", quantity_text))
        else None
    )
    if intent in {"offers", "draft"} and (
        quantity is None or len(ids) != (2 if linked else 1)
    ):
        return {"intent": "clarify", "outcome": "CLARIFY", "steps": 1}
    return {
        "intent": intent,
        "ids": ids,
        "query": (code or query)[:120],
        "packs": int(quantity.group(1)) if quantity else 0,
        "steps": 1,
    }


async def run_turn(
    message: str, allowed: frozenset[str], tool: Tool, deadline: float
) -> tuple[Outcome, int]:
    from pharmamatch.copilot.real_agent import run_real_turn
    from pharmamatch.providers.config import AIRuntimeConfig

    runtime_cfg = AIRuntimeConfig.from_env()
    if runtime_cfg.is_real:
        return await run_real_turn(
            cfg=runtime_cfg,
            message=message,
            allowed=allowed,
            known_tools=TOOL_NAMES,
            tool=tool,
            deadline=deadline,
            is_prohibited=bool(PROHIBITED.search(_normalized(message))),
        )

    calls = 0

    async def call(name: str, args: dict[str, object]) -> dict[str, Any] | None:
        nonlocal calls
        if name not in allowed or name not in TOOL_NAMES or calls == 6:
            return None
        calls += 1
        return await tool(name, args, calls)

    async def lookup(state: State) -> dict[str, object]:
        intent, ids = state["intent"], state["ids"]
        if intent in {"boundary", "clarify"}:
            return {}
        simple = {
            "invoice": ("get_invoice_exceptions", "invoiceId"),
            "order": ("get_purchase_status", "poId"),
            "receipt": ("get_purchase_status", "receiptId"),
            "document": ("get_document_status", "documentId"),
        }
        if intent in simple:
            name, argument = simple[intent]
            outcome = (
                "CLARIFY"
                if len(ids) != 1
                else (
                    "READ_RESULTS"
                    if await call(name, {argument: ids[0]}) is not None
                    else "GAP"
                )
            )
            return {"outcome": outcome, "steps": 2}
        if intent == "review":
            args: dict[str, object] = {"limit": 10}
            if len(ids) == 1:
                args["documentId"] = ids[0]
            return {
                "outcome": "READ_RESULTS"
                if await call("list_review_tasks", args) is not None
                else "GAP",
                "steps": 2,
            }
        if not state["query"]:
            return {"outcome": "CLARIFY", "steps": 2}
        catalog = await call("search_catalog", {"query": state["query"], "limit": 10})
        if catalog is None:
            return {"outcome": "GAP", "steps": 2}
        candidates = _objects(catalog.get("candidates"))
        exact = [
            item for item in candidates if item.get("skuCode") == state["query"].upper()
        ]
        if len(exact) != 1:
            return {"outcome": "CLARIFY", "steps": 2}
        sku_id, sku_revision = exact[0].get("id"), exact[0].get("revisionId")
        if not isinstance(sku_id, str) or not isinstance(sku_revision, str):
            return {"outcome": "GAP", "steps": 2}
        if intent == "search":
            return {
                "outcome": "READ_RESULTS"
                if await call("get_sku", {"skuId": sku_id}) is not None
                else "GAP",
                "steps": 2,
            }
        if intent == "inventory":
            stock_args: dict[str, object] = {"skuId": sku_id}
            if ids:
                stock_args["warehouseId"] = ids[0]
            return {
                "outcome": "READ_RESULTS"
                if await call("get_inventory", stock_args) is not None
                else "GAP",
                "steps": 2,
            }
        if not (0 < state["packs"] <= 100_000) or not ids:
            return {"outcome": "CLARIFY", "steps": 2}
        comparison = await call(
            "compare_offers",
            {"skuId": sku_id, "qtyPacks": state["packs"], "warehouseId": ids[0]},
        )
        if comparison is None:
            return {"outcome": "GAP", "steps": 2}
        if intent == "offers":
            return {"outcome": "READ_RESULTS", "steps": 2}
        offers = [
            offer
            for offer in _objects(comparison.get("offers"))
            if offer.get("eligible") is True
            and offer.get("requiresConfirmation") is False
        ]
        if len(offers) != 1:
            return {"outcome": "CLARIFY", "steps": 2}
        offer = offers[0]
        preview = await call(
            "preview_purchase_draft",
            {
                "warehouseId": ids[0],
                "supplierId": offer.get("supplierId"),
                **({"requestId": ids[1]} if len(ids) == 2 else {}),
                "lines": [
                    {
                        "skuId": sku_id,
                        "skuRevisionId": sku_revision,
                        "offerRevisionId": offer.get("revisionId"),
                        "qtyPacks": state["packs"],
                    }
                ],
            },
        )
        preview_id = preview.get("previewId") if preview else None
        if not isinstance(preview_id, str):
            return {"outcome": "GAP", "steps": 3}
        proposal = await call("propose_purchase_draft", {"previewId": preview_id})
        return {"outcome": "PROPOSAL" if proposal is not None else "GAP", "steps": 3}

    initial: State = {
        "message": message,
        "intent": "",
        "outcome": "GAP",
        "query": "",
        "ids": [],
        "packs": 0,
        "steps": 0,
    }
    builder = cast(GraphBuilder, StateGraph(State))
    builder.add_node("route", _route)
    builder.add_node("lookup", lookup)
    builder.add_edge(START, "route")
    builder.add_edge("route", "lookup")
    builder.add_edge("lookup", END)
    async with asyncio.timeout(deadline):
        state = await builder.compile().ainvoke(initial, config={"recursion_limit": 4})
    return state["outcome"], state["steps"]
