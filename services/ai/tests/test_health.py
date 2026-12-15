import pytest
from fastapi.testclient import TestClient

from app.main import app


def test_ready() -> None:
    client = TestClient(app)
    for path in ["/health/live", "/health/ready"]:
        response = client.get(path, headers={"x-request-id": "test-health"})
        assert response.status_code == 200
        assert response.json()["data"] == {"status": "ok"}
        assert response.headers["x-request-id"] == "test-health"
    assert client.post("/api/v1/warehouses").status_code == 404


def test_ready_real_mode_fails_closed_when_unconfigured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = TestClient(app)
    monkeypatch.setenv("MODEL_MODE", "real")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("OCR_BRIDGE_URL", raising=False)
    monkeypatch.delenv("SILICONFLOW_API_KEY", raising=False)
    monkeypatch.delenv("EMBEDDING_API_KEY", raising=False)
    monkeypatch.delenv("RERANK_API_KEY", raising=False)

    res = client.get("/health/ready")
    assert res.status_code == 503
    assert res.json()["code"] == "UNAVAILABLE"


def test_ready_real_mode_succeeds_when_configured_and_blocks_calibrated(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = TestClient(app)
    monkeypatch.setenv("MODEL_MODE", "real")
    monkeypatch.setenv("CALIBRATED_AUTO_ENABLED", "false")
    monkeypatch.setenv("PM_AI_CAPABILITIES", "extract,match,copilot")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test-123")
    monkeypatch.setenv("OCR_BRIDGE_URL", "http://127.0.0.1:8899")
    monkeypatch.setenv("SILICONFLOW_API_KEY", "sf-test-123")

    assert client.get("/health/ready").status_code == 200

    monkeypatch.setenv("CALIBRATED_AUTO_ENABLED", "true")
    assert client.get("/health/ready").status_code == 503


def test_ready_rejects_invalid_model_mode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = TestClient(app)
    monkeypatch.setenv("MODEL_MODE", "unknown")
    assert client.get("/health/ready").status_code == 503
