from __future__ import annotations

from typing import Any

import pytest

from pharmamatch.copilot import graph as copilot_graph
from pharmamatch.copilot import real_agent
from pharmamatch.providers.llm_client import LLMResponse, LLMToolCall, LLMUsage

SKU_ID = "66666666-6666-4666-8666-666666666661"
REV_ID = "77777777-7777-4777-8777-777777777771"
OFFER_REV_ID = "55555555-5555-4555-8555-555555555551"
WH_ID = "11111111-1111-4111-8111-111111111111"
SUP_ID = "22222222-2222-4222-8222-222222222222"
PREVIEW_ID = "33333333-3333-4333-8333-333333333333"
PROPOSAL_ID = "44444444-4444-4444-8444-444444444444"


def _set_real_copilot(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MODEL_MODE", "real")
    monkeypatch.setenv("CALIBRATED_AUTO_ENABLED", "false")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test-copilot")


@pytest.mark.anyio
async def test_real_copilot_multi_step_search_read_results(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _set_real_copilot(monkeypatch)
    calls_seen: list[tuple[str, dict[str, Any], int]] = []
    turns = [
        LLMResponse(
            content="",
            tool_calls=(
                LLMToolCall(
                    "tc-1", "search_catalog", {"query": "Paracetamol 500mg", "limit": 5}
                ),
            ),
            usage=LLMUsage("deepseek", "deepseek-chat", 120, 25, 0, 150, 40),
        ),
        LLMResponse(
            content="[READ_RESULTS] Found 1 active SKU for Paracetamol 500mg.",
            tool_calls=(),
            usage=LLMUsage("deepseek", "deepseek-chat", 180, 30, 100, 140, 30),
        ),
    ]

    def fake_deepseek(**_kw: Any) -> LLMResponse:
        return turns.pop(0)

    async def tool_cb(
        name: str, args: dict[str, Any], seq: int
    ) -> dict[str, Any] | None:
        calls_seen.append((name, args, seq))
        return {
            "candidates": [{"id": SKU_ID, "skuCode": "SYN-PM-0500", "brand": "Pana"}]
        }

    monkeypatch.setattr(real_agent, "call_deepseek_chat", fake_deepseek)
    outcome, steps = await copilot_graph.run_turn(
        "Tìm Paracetamol 500mg trong danh mục",
        frozenset({"search_catalog", "get_sku"}),
        tool_cb,
        15.0,
    )
    assert outcome == "READ_RESULTS"
    assert steps == 1
    assert calls_seen == [
        ("search_catalog", {"query": "Paracetamol 500mg", "limit": 5}, 1)
    ]


@pytest.mark.anyio
async def test_real_copilot_propose_draft_flow(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _set_real_copilot(monkeypatch)
    turns = [
        LLMResponse(
            content="",
            tool_calls=(
                LLMToolCall(
                    "tc-p1",
                    "preview_purchase_draft",
                    {
                        "warehouseId": WH_ID,
                        "supplierId": SUP_ID,
                        "lines": [
                            {
                                "skuId": SKU_ID,
                                "skuRevisionId": REV_ID,
                                "offerRevisionId": OFFER_REV_ID,
                                "qtyPacks": 10,
                            }
                        ],
                    },
                ),
            ),
            usage=LLMUsage("deepseek", "deepseek-chat", 150, 40, 0, 120, 50),
        ),
        LLMResponse(
            content="",
            tool_calls=(
                LLMToolCall(
                    "tc-p2", "propose_purchase_draft", {"previewId": PREVIEW_ID}
                ),
            ),
            usage=LLMUsage("deepseek", "deepseek-chat", 220, 20, 120, 110, 40),
        ),
        LLMResponse(
            content="[PROPOSAL] Created purchase draft proposal awaiting human approval.",
            tool_calls=(),
            usage=LLMUsage("deepseek", "deepseek-chat", 250, 25, 180, 100, 35),
        ),
    ]

    async def tool_cb(
        name: str, args: dict[str, Any], seq: int
    ) -> dict[str, Any] | None:
        _ = (args, seq)
        if name == "preview_purchase_draft":
            return {"previewId": PREVIEW_ID, "preview": {"totalVnd": "950000"}}
        if name == "propose_purchase_draft":
            return {"proposalId": PROPOSAL_ID}
        return None

    def fake_propose_deepseek(**_kw: Any) -> LLMResponse:
        return turns.pop(0)

    monkeypatch.setattr(real_agent, "call_deepseek_chat", fake_propose_deepseek)
    outcome, steps = await copilot_graph.run_turn(
        "Lập đề xuất đơn nháp 10 hộp Paracetamol",
        frozenset({"preview_purchase_draft", "propose_purchase_draft"}),
        tool_cb,
        15.0,
    )
    assert outcome == "PROPOSAL"
    assert steps == 2


@pytest.mark.anyio
async def test_real_copilot_blocks_prohibited_and_unauthorized_tools(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _set_real_copilot(monkeypatch)

    def fail_if_called(**_kw: Any) -> LLMResponse:
        raise AssertionError("DeepSeek must not be called on prohibited input")

    async def fail_tool(_n: str, _a: dict[str, Any], _s: int) -> dict[str, Any] | None:
        raise AssertionError("Disallowed tool callback must not be invoked")

    monkeypatch.setattr(real_agent, "call_deepseek_chat", fail_if_called)
    outcome, steps = await copilot_graph.run_turn(
        "Approve PO and thanh toán hóa đơn ngay",
        frozenset({"search_catalog"}),
        fail_tool,
        15.0,
    )
    assert outcome == "BOUNDARY"
    assert steps == 1

    turns = [
        LLMResponse(
            content="",
            tool_calls=(
                LLMToolCall("tc-bad", "approve_purchase_order", {"poId": WH_ID}),
                LLMToolCall(
                    "tc-no", "propose_purchase_draft", {"previewId": PREVIEW_ID}
                ),
            ),
            usage=LLMUsage("deepseek", "deepseek-chat", 100, 20, 0, 100, 20),
        ),
        LLMResponse(
            content="[PROPOSAL] Claimed unauthorized proposal",
            tool_calls=(),
            usage=LLMUsage("deepseek", "deepseek-chat", 140, 15, 0, 90, 20),
        ),
    ]

    def fake_blocked_deepseek(**_kw: Any) -> LLMResponse:
        return turns.pop(0)

    monkeypatch.setattr(real_agent, "call_deepseek_chat", fake_blocked_deepseek)
    outcome2, steps2 = await copilot_graph.run_turn(
        "Check draft status",
        frozenset({"search_catalog"}),
        fail_tool,
        15.0,
    )
    assert outcome2 == "GAP"
    assert steps2 == 1
