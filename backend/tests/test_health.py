from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"ok": True}


def test_rag_search() -> None:
    response = client.post("/api/rag/search", json={"query": "refund duplicate charge", "top_k": 3})
    assert response.status_code == 200
    data = response.json()
    assert "results" in data
