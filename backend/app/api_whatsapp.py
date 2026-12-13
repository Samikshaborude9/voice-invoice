"""WhatsApp Cloud API webhook. Meta calls this; it is NOT behind the X-API-Key (Meta's signature is checked instead)."""

from __future__ import annotations

import hashlib
import hmac
import logging
from collections import OrderedDict

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.core.database import SessionLocal
from app.models import WhatsAppMessage
from app.services.whatsapp_service import WhatsAppBot

logger = logging.getLogger("voice_invoice.whatsapp")
whatsapp = APIRouter(prefix="/whatsapp", tags=["whatsapp"])

_seen: "OrderedDict[str, None]" = OrderedDict()  # fast in-memory check; the database is the real record


def _first_time(message_id: str) -> bool:
    """Meta retries deliveries, possibly to another instance: claim each message id once, in the database."""
    if not message_id:
        return True
    if message_id in _seen:
        return False
    with SessionLocal() as db:
        db.add(WhatsAppMessage(id=message_id))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            return False
    _seen[message_id] = None
    while len(_seen) > 2000:
        _seen.popitem(last=False)
    return True


@whatsapp.get("/webhook")
def verify(
    mode: str = Query(alias="hub.mode", default=""),
    token: str = Query(alias="hub.verify_token", default=""),
    challenge: str = Query(alias="hub.challenge", default=""),
) -> Response:
    """Meta's one-time handshake when you save the webhook URL."""
    expected = settings.whatsapp_verify_token
    if mode == "subscribe" and expected and hmac.compare_digest(token, expected):
        return Response(content=challenge, media_type="text/plain")
    raise HTTPException(status_code=403, detail="Verification failed")


def _run(messages: list[tuple[str, dict]]) -> None:
    with SessionLocal() as db:
        bot = WhatsAppBot(db)
        for phone, message in messages:
            bot.handle_message(phone, message)


@whatsapp.post("/webhook")
async def receive(request: Request, background: BackgroundTasks) -> dict[str, str]:
    if not settings.whatsapp_configured:
        raise HTTPException(status_code=503, detail="WhatsApp is not configured")
    raw = await request.body()
    if settings.whatsapp_app_secret:
        signature = request.headers.get("x-hub-signature-256", "")
        good = "sha256=" + hmac.new(settings.whatsapp_app_secret.encode(), raw, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, good):
            raise HTTPException(status_code=401, detail="Bad signature")
    else:
        logger.warning("WHATSAPP_APP_SECRET is empty - webhook signatures are not verified.")

    allowed = settings.whatsapp_allowed_list
    todo: list[tuple[str, dict]] = []
    for entry in (await request.json()).get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for status in value.get("statuses", []):
                # Delivery reports for messages we sent; failures carry Meta's error code and reason.
                if status.get("status") == "failed" or status.get("errors"):
                    logger.error("WhatsApp delivery to %s %s: %s", status.get("recipient_id"), status.get("status"), status.get("errors"))
                else:
                    logger.info("WhatsApp message to %s is %s", status.get("recipient_id"), status.get("status"))
            for message in value.get("messages", []):
                phone = str(message.get("from", ""))
                if not phone or not _first_time(str(message.get("id", ""))):
                    continue
                if allowed and phone not in allowed:
                    logger.warning("Ignoring WhatsApp message from unlisted number %s", phone)
                    continue
                todo.append((phone, message))
    if todo:
        if settings.vercel:
            # Serverless may freeze the function once the response is sent, so finish the work first.
            await run_in_threadpool(_run, todo)
        else:
            background.add_task(_run, todo)  # answer Meta within seconds; the bot replies via the send API
    return {"status": "ok"}
