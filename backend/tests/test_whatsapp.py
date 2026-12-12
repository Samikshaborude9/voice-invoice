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
