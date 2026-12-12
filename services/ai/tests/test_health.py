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
