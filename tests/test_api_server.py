from fastapi.testclient import TestClient

from server.main import app

client = TestClient(app)


def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_chat_endpoint():
    resp = client.post("/chat", json={"user_id": "api_user", "message": "Bonjour"})
    assert resp.status_code == 200
    body = resp.json()
    assert "message" in body
    assert body["conversation_id"]


def test_history_endpoint_after_chat():
    client.post("/chat", json={"user_id": "history_user", "message": "Bonjour, j'ai un problème"})
    resp = client.get("/history/history_user")
    assert resp.status_code == 200
    assert len(resp.json()["messages"]) >= 2


def test_metrics_endpoint():
    resp = client.get("/metrics")
    assert resp.status_code == 200
    assert "total_messages" in resp.json()


def test_knowledge_list_is_public():
    resp = client.get("/knowledge")
    assert resp.status_code == 200
    assert len(resp.json()) >= 4
