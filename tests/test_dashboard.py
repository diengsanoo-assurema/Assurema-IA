from fastapi.testclient import TestClient

from server.main import app

client = TestClient(app)


def test_root_redirects_to_dashboard():
    resp = client.get("/", follow_redirects=False)
    assert resp.status_code in (302, 307)
    assert resp.headers["location"] == "/dashboard/"


def test_dashboard_index_served():
    resp = client.get("/dashboard/")
    assert resp.status_code == 200
    assert "Assurema-IA" in resp.text


def test_dashboard_assets_served():
    assert client.get("/dashboard/app.js").status_code == 200
    assert client.get("/dashboard/styles.css").status_code == 200
