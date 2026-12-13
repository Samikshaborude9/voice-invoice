from app.core.database import SessionLocal
from app.services.whatsapp_service import WhatsAppBot


class FakeClient:
    def __init__(self):
        self.sent = []
        self.media = {}
        self.audio = []
        self.documents = []

    def send_text(self, to, body):
        self.sent.append((to, body))

    def upload_media(self, data, mime, filename):
        media_id = f"m{len(self.media) + 1}"
        self.media[media_id] = (data, mime, filename)
        return media_id

    def send_audio(self, to, media_id):
        self.audio.append((to, media_id))

    def send_document(self, to, media_id, filename, caption):
        self.documents.append((to, media_id, filename, caption))

    def download_media(self, media_id):
        return b"fake-ogg"


def _text(body, mid="x"):
    return {"id": mid, "type": "text", "text": {"body": body}}


def _save_a_bill(bot, phone):
    """Talk a sales bill all the way to saved."""
    for line in ["Rahul ke liye sales bill banao", "Urea 2 bag 270 rupaye", "save", "yes"]:
        bot.handle_message(phone, _text(line))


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


def test_saved_bill_is_sent_as_pdf(client):
    with SessionLocal() as db:
        fake = FakeClient()
        bot = WhatsAppBot(db, fake)
        _save_a_bill(bot, "919999900010")
        assert any("saved" in body.lower() for _, body in fake.sent), fake.sent
        assert len(fake.documents) == 1
        _, media_id, filename, caption = fake.documents[0]
        data, mime, _ = fake.media[media_id]
        assert data.startswith(b"%PDF") and mime == "application/pdf" and filename.endswith(".pdf")
        assert "Forward this PDF" in caption

        bot.handle_message("919999900010", _text("bill bhejo"))  # resend the last bill
        assert len(fake.documents) == 2


def test_voice_note_gets_a_spoken_reply(client, monkeypatch):
    from app.core.config import settings
    from app.services import whatsapp_service

    monkeypatch.setattr(settings, "azure_openai_api_key", "k")
    monkeypatch.setattr(settings, "azure_openai_endpoint", "https://x")
    monkeypatch.setattr(settings, "azure_openai_tts_deployment", "tts")
    monkeypatch.setattr(whatsapp_service, "transcribe", lambda audio: "Rahul ke liye sales bill banao")
    monkeypatch.setattr(whatsapp_service, "synthesize", lambda text, lang: b"ID3-fake-mp3")
    with SessionLocal() as db:
        fake = FakeClient()
        WhatsAppBot(db, fake).handle_message("919999900011", {"id": "v1", "type": "audio", "audio": {"id": "a1"}})
        assert fake.sent and fake.sent[0][1].startswith('I heard: "Rahul')
        assert len(fake.audio) == 1
        assert fake.media[fake.audio[0][1]][1] == "audio/mpeg"


def test_text_message_gets_no_voice_note(client, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "azure_openai_tts_deployment", "tts")
    with SessionLocal() as db:
        fake = FakeClient()
        WhatsAppBot(db, fake).handle_message("919999900012", _text("Rahul ke liye sales bill banao"))
        assert fake.sent and not fake.audio


def test_payment_reminder(client, monkeypatch):
    from decimal import Decimal

    from app.services.invoice_service import InvoiceService

    with SessionLocal() as db:
        bot = WhatsAppBot(db, FakeClient())
        assert "Whose reminder" in bot.handle("919999900013", "payment reminder bhejo")
        monkeypatch.setattr(InvoiceService, "outstanding", lambda self, party: Decimal("1500"))
        reply = bot.handle("919999900013", "Rahul ko payment reminder bhejo")
        assert "Rs. 1,500.00" in reply
        assert "wa.me/" in reply or "phone number" in reply
