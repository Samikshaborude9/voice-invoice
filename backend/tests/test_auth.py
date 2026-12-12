import pytest

from app.core.config import settings


@pytest.fixture()
def locked():
    settings.require_login = True
    yield
    settings.require_login = False


def test_signup_login_me(client):
    body = {"email": "Owner@Shop.com", "password": "correct-horse", "name": "Owner"}
    res = client.post("/api/v1/auth/signup", json=body)
    assert res.status_code == 201 and res.json()["user"]["email"] == "owner@shop.com"
    assert client.post("/api/v1/auth/signup", json=body).status_code == 409
    assert client.post("/api/v1/auth/signup", json={**body, "email": "x@y.com", "password": "short"}).status_code == 422
    assert client.post("/api/v1/auth/login", json={"email": "owner@shop.com", "password": "nope"}).status_code == 401
    token = client.post("/api/v1/auth/login", json={"email": "owner@shop.com", "password": "correct-horse"}).json()["access_token"]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200 and me.json()["name"] == "Owner"


def test_require_login_gates_data_routes(client, locked):
    assert client.get("/api/v1/products").status_code == 401
    assert client.get("/api/v1/health").status_code == 200
    token = client.post("/api/v1/auth/signup", json={"email": "a@b.com", "password": "password123"}).json()["access_token"]
    assert client.get("/api/v1/products", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    assert client.get("/api/v1/products", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_google_login(client, monkeypatch):
    from app import api_auth

    settings.google_client_id = "cid"
    info = {"aud": "cid", "email_verified": "true", "sub": "g-1", "email": "G@Shop.com", "name": "Gee"}

    class Res:
        status_code = 200
        def json(self): return info

    monkeypatch.setattr(api_auth.httpx, "get", lambda *a, **k: Res())
    try:
        ok = client.post("/api/v1/auth/google", json={"credential": "x" * 20})
        assert ok.status_code == 200 and ok.json()["user"]["email"] == "g@shop.com"
        info["aud"] = "someone-elses-app"
        assert client.post("/api/v1/auth/google", json={"credential": "x" * 20}).status_code == 401
    finally:
        settings.google_client_id = ""
