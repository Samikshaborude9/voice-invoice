from app.core.database import SessionLocal
from app.services.whatsapp_service import WhatsAppBot


class FakeClient:
    def __init__(self):
        self.sent = []

    def send_text(self, to, body):
        self.sent.append((to, body))


def test_text_flow_keeps_one_draft_per_phone(client):
    with SessionLocal() as db:
        bot = WhatsAppBot(db, FakeClient())
        first = bot.handle("919999900001", "Rahul ke liye sales bill banao")
        assert first
        bot.handle("919999900001", "Nexa 2 nag 200 rupaye each 18% GST")
        a = bot._draft_for("919999900001").id
        assert bot._draft_for("919999900001").id == a
        assert bot._draft_for("919999900002").id != a
        assert "New sales bill started" in bot.handle("919999900001", "new")
        assert bot._draft_for("919999900001").id != a


def test_webhook_verification(client):
    from app.core.config import settings
    settings.whatsapp_verify_token = "tok"
    ok = client.get("/api/v1/whatsapp/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "tok", "hub.challenge": "123"})
    assert ok.status_code == 200 and ok.text == "123"
    bad = client.get("/api/v1/whatsapp/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "x", "hub.challenge": "123"})
    assert bad.status_code == 403


def test_webhook_handles_a_retried_message_once(client, monkeypatch):
    from app import api_whatsapp
    from app.core.config import settings

    handled = []
    monkeypatch.setattr(api_whatsapp, "_run", lambda todo: handled.extend(todo))
    monkeypatch.setattr(settings, "whatsapp_access_token", "t")
    monkeypatch.setattr(settings, "whatsapp_phone_number_id", "1")
    monkeypatch.setattr(settings, "whatsapp_app_secret", "")
    monkeypatch.setattr(settings, "whatsapp_allowed_numbers", "")
    monkeypatch.setattr(settings, "vercel", True)  # inline path: done before the response
    body = {"entry": [{"changes": [{"value": {"messages": [
        {"id": "wamid.retry-test", "from": "919999900003", "type": "text", "text": {"body": "hi"}}
    ]}}]}]}

    assert client.post("/api/v1/whatsapp/webhook", json=body).status_code == 200
    assert len(handled) == 1
    api_whatsapp._seen.clear()  # a retry landing on another instance has an empty memory
    assert client.post("/api/v1/whatsapp/webhook", json=body).status_code == 200
    assert len(handled) == 1
