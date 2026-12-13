"""WhatsApp bridge: text / voice note in -> same VoiceEngine as the web app -> reply back on WhatsApp.

Replies are text, plus a spoken voice note when the user sent one (needs AZURE_OPENAI_TTS_DEPLOYMENT),
plus the bill as a PDF once it is saved.
"""

from __future__ import annotations

import logging
import re
from urllib.parse import quote

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Invoice, Party, WhatsAppSession
from app.services import insights
from app.services.invoice_service import InvoiceService
from app.services.speech import synthesize, transcribe  # noqa: F401  (transcribe is re-exported for older imports)
from app.services.voice_engine import Reply, VoiceEngine

logger = logging.getLogger("voice_invoice.whatsapp")

_NEW_BILL = re.compile(r"^\s*(new|naya|nayi|nava|navin)\b.*$", re.IGNORECASE)
_HELP = re.compile(r"^\s*(help|hi|hello|namaste|menu)\s*[.!]*\s*$", re.IGNORECASE)
_REMIND = re.compile(r"remind|reminder|tagada|tagaada|yaad dila|aathvan|athavan|याद|आठवण|तगादा", re.IGNORECASE)
_SEND_WORD = r"(send|bhej|bhejo|pathav|pathva|bhijwa|भेज|पाठव)"
_DOC_WORD = r"(bill|invoice|pdf|बिल)"
_SEND_BILL = re.compile(rf"{_SEND_WORD}.*{_DOC_WORD}|{_DOC_WORD}.*{_SEND_WORD}", re.IGNORECASE)

HELP_TEXT = (
    "CounterTalk on WhatsApp\n"
    "Send a text or a voice note, e.g.:\n"
    "- Rahul ke liye sales bill banao\n"
    "- Nexa 2 nag, 200 rupaye each, 18% GST\n"
    "- Save, then Yes (you get the PDF bill)\n"
    "- Who owes me the most? / Aaj ki sales kitni?\n"
    "- Rahul ko payment reminder bhejo\n"
    "- Bill bhejo (sends the last bill again)\n"
    "Send *new* (or *new purchase*) to start another bill."
)


def _rupees(value: object) -> str:
    return f"Rs. {float(value or 0):,.2f}"


def _wa_link(phone: str | None, text: str) -> str:
    digits = "".join(c for c in (phone or "") if c.isdigit())
    if len(digits) == 10:
        digits = "91" + digits  # Indian mobile numbers are usually saved without the country code
    return f"https://wa.me/{digits}?text={quote(text)}"


class WhatsAppClient:
    def __init__(self) -> None:
        self._base = f"https://graph.facebook.com/{settings.whatsapp_graph_version}"
        self._headers = {"Authorization": f"Bearer {settings.whatsapp_access_token}"}

    def _send(self, to: str, payload: dict) -> None:
        res = httpx.post(
            f"{self._base}/{settings.whatsapp_phone_number_id}/messages",
            headers=self._headers,
            json={"messaging_product": "whatsapp", "to": to, **payload},
            timeout=20,
        )
        if res.status_code >= 400:
            logger.error("WhatsApp send failed %s: %s", res.status_code, res.text)

    def send_text(self, to: str, body: str) -> None:
        self._send(to, {"type": "text", "text": {"body": body[:4000]}})

    def upload_media(self, data: bytes, mime: str, filename: str) -> str:
        res = httpx.post(
            f"{self._base}/{settings.whatsapp_phone_number_id}/media",
            headers=self._headers,
            data={"messaging_product": "whatsapp", "type": mime},
            files={"file": (filename, data, mime)},
            timeout=60,
        )
        res.raise_for_status()
        return res.json()["id"]

    def send_audio(self, to: str, media_id: str) -> None:
        self._send(to, {"type": "audio", "audio": {"id": media_id}})

    def send_document(self, to: str, media_id: str, filename: str, caption: str) -> None:
        self._send(to, {"type": "document", "document": {"id": media_id, "filename": filename, "caption": caption[:1000]}})

    def download_media(self, media_id: str) -> bytes:
        meta = httpx.get(f"{self._base}/{media_id}", headers=self._headers, timeout=20)
        meta.raise_for_status()
        data = httpx.get(meta.json()["url"], headers=self._headers, timeout=60)  # URL needs the token too
        data.raise_for_status()
        return data.content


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
        # Set by handle() for handle_message(): what to say aloud, in which language, and a bill to attach.
        self.spoken = ""
        self.lang = "en"
        self.attach: Invoice | None = None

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

    def _last_saved(self, phone: str) -> Invoice | None:
        session = self.db.get(WhatsAppSession, phone)
        if session and session.invoice_id:
            mine = self.db.get(Invoice, session.invoice_id)
            if mine is not None and mine.status == "SAVED":
                return mine
        return self.db.scalars(select(Invoice).where(Invoice.status == "SAVED").order_by(Invoice.saved_at.desc()).limit(1)).first()

    def _reminder(self, text: str) -> str:
        party = insights._mentioned(self.db, text, Party, "name")
        if party is None:
            return "Whose reminder? Say the name, e.g. *Rahul ko payment reminder bhejo*."
        owed = self.svc.outstanding(party)
        if owed <= 0:
            return f"{party.name} has nothing outstanding, so no reminder is needed."
        message = (
            f"Namaste {party.name} ji, a gentle reminder: {_rupees(owed)} is pending on your account. "
            "Please pay at your convenience. Thank you!"
        )
        link = _wa_link(party.phone, message)
        tail = f"Tap to send it to {party.name}:\n{link}" if party.phone else f"Add {party.name}'s phone number in Customers to send it in one tap. Message:\n{message}"
        self.spoken = f"{party.name} owes {_rupees(owed)}. Reminder is ready to send."
        return f"{party.name} owes {_rupees(owed)}.\n\n{tail}"

    def _bill_caption(self, invoice: Invoice) -> str:
        who = invoice.party_name or "Walk-in customer"
        return f"{invoice.bill_number} - {who} - Total {_rupees(invoice.grand_total)}. Forward this PDF to {who}."

    def handle(self, phone: str, text: str, source: str = "typed") -> str:
        """Run one message through the voice engine and return the text to send back."""
        self.spoken, self.lang, self.attach = "", "en", None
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
            self.spoken = f"New {bill_type.lower()} bill started. Tell me the customer and items."
            return self.spoken
        invoice = self._draft_for(phone)
        if not invoice.pending:  # a question in the middle of a clarification is an answer, not a query
            if _REMIND.search(text):
                return self._reminder(text)
            if _SEND_BILL.search(text) and not invoice.items:
                last = self._last_saved(phone)
                if last is None:
                    return "There is no saved bill yet. Make one and say *save*."
                self.attach = last
                self.spoken = f"Sending bill {last.bill_number}."
                return f"Here is bill {last.bill_number} ({_rupees(last.grand_total)})."
            info = insights.answer(self.db, text)
            if info:
                self.spoken = info
                return info
        reply = VoiceEngine(self.db).process(invoice, text, source=source, language="auto")
        self.spoken, self.lang = reply.speak, reply.lang
        if reply.invoice.status == "SAVED" and reply.invoice.bill_number:
            self.attach = reply.invoice
        return format_reply(reply)

    def _send_pdf(self, phone: str, invoice: Invoice) -> None:
        from app.services.invoice_pdf import invoice_pdf

        pdf = invoice_pdf(self.db, invoice)
        name = f"{(invoice.bill_number or 'bill').replace('/', '-')}.pdf"
        self.client.send_document(phone, self.client.upload_media(pdf, "application/pdf", name), name, self._bill_caption(invoice))

    def _send_voice(self, phone: str, text: str, lang: str) -> None:
        audio = synthesize(text, lang)
        self.client.send_audio(phone, self.client.upload_media(audio, "audio/mpeg", "reply.mp3"))

    def handle_message(self, phone: str, message: dict) -> None:
        kind = message.get("type")
        voice_in = kind in ("audio", "voice")
        try:
            if kind == "text":
                answer = self.handle(phone, message["text"]["body"])
            elif voice_in:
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
            answer, self.attach, self.spoken = "Sorry, something went wrong. Please try again.", None, ""
        self.client.send_text(phone, answer)
        # Extras never block the text reply: a failure here is logged and the chat goes on.
        if voice_in and self.spoken and settings.tts_configured:
            try:
                self._send_voice(phone, self.spoken, self.lang)
            except Exception:
                logger.exception("WhatsApp voice reply failed for %s", phone)
        if self.attach is not None:
            try:
                self._send_pdf(phone, self.attach)
            except Exception:
                logger.exception("WhatsApp PDF send failed for %s", phone)
