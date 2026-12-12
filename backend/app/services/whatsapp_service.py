"""WhatsApp bridge: text / voice note in -> same VoiceEngine as the web app -> reply back on WhatsApp."""

from __future__ import annotations

import logging
import re

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Invoice, WhatsAppSession
from app.services import insights
from app.services.invoice_service import InvoiceService
from app.services.voice_engine import Reply, VoiceEngine

logger = logging.getLogger("voice_invoice.whatsapp")

_NEW_BILL = re.compile(r"^\s*(new|naya|nayi|nava|navin)\b.*$", re.IGNORECASE)
_HELP = re.compile(r"^\s*(help|hi|hello|namaste|menu)\s*[.!]*\s*$", re.IGNORECASE)
HELP_TEXT = (
    "VoiceBill on WhatsApp\n"
    "Send a text or a voice note, e.g.:\n"
    "- Rahul ke liye sales bill banao\n"
    "- Nexa 2 nag, 200 rupaye each, 18% GST\n"
    "- Save, then Yes\n"
    "- Who owes me the most? / Aaj ki sales kitni?\n"
    "Send *new* (or *new purchase*) to start another bill."
)


class WhatsAppClient:
    def __init__(self) -> None:
        self._base = f"https://graph.facebook.com/{settings.whatsapp_graph_version}"
        self._headers = {"Authorization": f"Bearer {settings.whatsapp_access_token}"}

    def send_text(self, to: str, body: str) -> None:
        res = httpx.post(
            f"{self._base}/{settings.whatsapp_phone_number_id}/messages",
            headers=self._headers,
            json={"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": body[:4000]}},
            timeout=20,
        )
        if res.status_code >= 400:
            logger.error("WhatsApp send failed %s: %s", res.status_code, res.text)

    def download_media(self, media_id: str) -> bytes:
        meta = httpx.get(f"{self._base}/{media_id}", headers=self._headers, timeout=20)
        meta.raise_for_status()
        data = httpx.get(meta.json()["url"], headers=self._headers, timeout=60)  # URL needs the token too
        data.raise_for_status()
        return data.content


def transcribe(audio: bytes, filename: str = "voice.ogg", mime: str = "audio/ogg") -> str:
    """Speech-to-text with Azure OpenAI. Raises RuntimeError when no transcription deployment is configured."""
    if not (settings.azure_openai_configured and settings.azure_openai_transcribe_deployment):
        raise RuntimeError("voice notes need AZURE_OPENAI_TRANSCRIBE_DEPLOYMENT")
    from openai import AzureOpenAI

    client = AzureOpenAI(
        api_key=settings.azure_openai_api_key,
        azure_endpoint=settings.azure_openai_endpoint,
        api_version=settings.azure_openai_api_version,
        timeout=settings.azure_openai_timeout_seconds,
    )
    res = client.audio.transcriptions.create(
        model=settings.azure_openai_transcribe_deployment,
        file=(filename, audio, mime),
        prompt="Billing: customer, product, quantity, rate, GST, discount, freight. Hindi, Marathi or English.",
    )
    return (res.text or "").strip()


def format_reply(reply: Reply) -> str:
    inv = reply.invoice
    parts = [m.text for m in reply.messages]
    if inv.items and inv.status == "DRAFT":
        lines = [f"{i.line_no}. {i.product_name} x {i.quantity:g} @ {float(i.rate):g} = {float(i.line_total):,.2f}" for i in inv.items]
        head = f"{inv.bill_type.replace('_', ' ').title()} bill" + (f" - {inv.party_name}" if inv.party_name else "")
        parts.append(f"{head}\n" + "\n".join(lines) + f"\nTotal: {float(inv.grand_total):,.2f}")
    if inv.status == "SAVED" and inv.bill_number:
        parts.append(f"Bill {inv.bill_number} saved. Total {float(inv.grand_total):,.2f}")
    return "\n\n".join(p for p in parts if p).strip() or "OK"


class WhatsAppBot:
    def __init__(self, db: Session, client: WhatsAppClient | None = None) -> None:
        self.db = db
        self.client = client or WhatsAppClient()
        self.svc = InvoiceService(db)

    def _draft_for(self, phone: str, bill_type: str | None = None) -> Invoice:
        """The phone's open draft, or a fresh one (also when asked for a different bill type)."""
        session = self.db.get(WhatsAppSession, phone)
        invoice = self.db.get(Invoice, session.invoice_id) if session and session.invoice_id else None
        usable = invoice is not None and invoice.status == "DRAFT" and (bill_type is None or invoice.bill_type == bill_type)
        if usable:
            return invoice
        invoice = self.svc.create_draft(bill_type or "SALES", "auto")
        if session is None:
            self.db.add(WhatsAppSession(phone=phone, invoice_id=invoice.id))
        else:
            session.invoice_id = invoice.id
        self.db.commit()
        return invoice

    def handle(self, phone: str, text: str, source: str = "typed") -> str:
        """Run one message through the voice engine and return the text to send back."""
        if _HELP.match(text):
            return HELP_TEXT
        new = _NEW_BILL.match(text)
        if new:
            bill_type = "PURCHASE" if re.search(r"purchase|kharid|khareed", text, re.IGNORECASE) else "SALES"
            invoice = self._draft_for(phone, bill_type)
            if invoice.items or invoice.party_id:  # reuse only an empty draft; otherwise really start over
                session = self.db.get(WhatsAppSession, phone)
                invoice.status = "CANCELLED"
                session.invoice_id = None
                self.db.commit()
                invoice = self._draft_for(phone, bill_type)
            return f"New {bill_type.lower()} bill started. Tell me the customer and items."
        invoice = self._draft_for(phone)
        if not invoice.pending:  # a question in the middle of a clarification is an answer, not a query
            info = insights.answer(self.db, text)
            if info:
                return info
        reply = VoiceEngine(self.db).process(invoice, text, source=source, language="auto")
        return format_reply(reply)

    def handle_message(self, phone: str, message: dict) -> None:
        kind = message.get("type")
        try:
            if kind == "text":
                answer = self.handle(phone, message["text"]["body"])
            elif kind in ("audio", "voice"):
                try:
                    heard = transcribe(self.client.download_media(message["audio"]["id"]))
                except RuntimeError as err:
                    self.client.send_text(phone, f"Voice notes are not set up yet ({err}). Please type your command.")
                    return
                if not heard:
                    self.client.send_text(phone, "I couldn't hear anything in that voice note. Please try again.")
                    return
                answer = f'I heard: "{heard}"\n\n' + self.handle(phone, heard, source="voice")
            else:
                answer = "Please send a text or a voice note."
        except Exception:
            logger.exception("WhatsApp handling failed for %s", phone)
            self.db.rollback()
            answer = "Sorry, something went wrong. Please try again."
        self.client.send_text(phone, answer)
