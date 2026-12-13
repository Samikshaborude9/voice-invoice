"""Voice handlers for udhaar: record money received / paid, and reverse the last receipt.

Same safety rules as bills: an unclear name gets the numbered "which one?" question, and nothing is saved or
reversed without an explicit yes. Used by VoiceEngine; `run` is the engine's Run object.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.intelligence import actions as A
from app.intelligence.matching import match_option_by_text, match_party
from app.models import Invoice, Party, Receipt
from app.services import messages as M
from app.services.receipt_service import ReceiptService, utc_naive

PENDING_KINDS = {"receipt_party", "receipt_confirm", "receipt_reverse"}
DIRECTION = {"received": "RECEIVED", "paid": "PAID"}


def _label(party: Party) -> str:
    return f"{party.name} ({party.city})" if party.city else party.name


class ReceiptVoice:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.svc = ReceiptService(db)

    def _parties(self, party_type: str | None = None) -> list[Party]:
        stmt = select(Party).where(Party.is_active.is_(True))
        if party_type:
            stmt = stmt.where(Party.party_type == party_type)
        return list(self.db.scalars(stmt.order_by(Party.name)))

    def _balance(self, party: Party, lang: str) -> str:
        return M.balance_text(party.party_type, float(self.svc.bills.outstanding(party)), lang)

    # ============================================================ record: understand + read back
    def propose(self, run, invoice: Invoice, action: A.RecordReceipt) -> None:
        party = self.db.get(Party, action.party_id) if action.party_id else self._resolve(run, invoice, action)
        if party is None:
            return
        lang = run.lang
        preview = self.svc.preview(party, DIRECTION[action.direction], action.amount)
        if preview.advance > 0:  # more than was due: warn, never block; the rest stays as an advance
            extra = M.money(float(preview.advance))
            if preview.before > 0:
                run.say("warning", M.t("rc_advance", lang, party=party.name, owed=M.money(float(preview.before)), extra=extra))
            else:
                run.say("warning", M.t("rc_advance_none", lang, party=party.name, extra=extra))
        prompt = M.t(
            f"rc_confirm_{action.direction}", lang, party=party.name, amount=M.money(action.amount),
            mode=M.mode_word(action.mode, lang), balance=M.balance_text(party.party_type, float(preview.after), lang),
        )
        payload = action.model_copy(update={"party_id": party.id}).model_dump(exclude_none=True)
        invoice.pending = {"kind": "receipt_confirm", "prompt": prompt, "options": [], "action": payload, "remaining": []}
        run.status = "confirm"
        run.say("question", prompt)

    def _resolve(self, run, invoice: Invoice, action: A.RecordReceipt) -> Party | None:
        """Customers first for money received, suppliers first for money paid; then everybody."""
        if action.role:
            decisions = [match_party(self._parties(action.role.upper()), action.party)]
        else:
            prefer = "CUSTOMER" if action.direction == "received" else "SUPPLIER"
            decisions = [match_party(self._parties(prefer), action.party), match_party(self._parties(), action.party)]
        for decision in decisions:
            if decision.kind == "match":
                return decision.entity
        unsure = next((dec for dec in decisions if dec.kind in ("ambiguous", "suggest")), None)
        if unsure is None:
            run.say("error", M.t("rc_party_not_found", run.lang, name=action.party))
            return None
        options = [{"index": i, "id": m.entity.id, "label": _label(m.entity)} for i, m in enumerate(unsure.matches, 1)]
        if unsure.kind == "ambiguous":
            prompt = M.t("rc_ask_party", run.lang, options=M.options_text([o["label"] for o in options], run.lang))
        else:
            options = options[:1]
            prompt = M.t("rc_suggest_party", run.lang, name=options[0]["label"])
        invoice.pending = {"kind": "receipt_party", "prompt": prompt, "options": options,
                           "action": action.model_dump(exclude_none=True), "remaining": []}
        run.status = "clarify"
        run.say("question", prompt)
        return None

    # ============================================================ reverse
    def propose_reverse(self, run, invoice: Invoice, action: A.ReverseReceipt) -> None:
        party_ids = None
        if action.party:
            decision = match_party(self._parties(), action.party)
            if decision.kind == "none" or not decision.matches:
                run.say("error", M.t("rc_party_not_found", run.lang, name=action.party))
                return
            party_ids = [decision.entity.id] if decision.kind == "match" else [m.entity.id for m in decision.matches]
        self.ask_reverse(run, invoice, self.svc.latest_active(party_ids))

    def ask_reverse(self, run, invoice: Invoice, receipt: Receipt | None) -> None:
        if receipt is None:
            run.say("error", M.t("rc_nothing_to_reverse", run.lang))
            return
        prompt = M.t(f"rc_reverse_{receipt.direction.lower()}", run.lang, number=receipt.receipt_number,
                     amount=M.money(float(receipt.amount)), party=receipt.party_name)
        invoice.pending = {"kind": "receipt_reverse", "prompt": prompt, "options": [],
                           "action": {"receipt_id": str(receipt.id)}, "remaining": []}
        run.status = "confirm"
        run.say("question", prompt)

    def undo_target(self, invoice: Invoice, last_bill_change) -> Receipt | None:
        """Plain "undo" right after saving a receipt on this bill screen means: reverse that receipt."""
        receipt = self.svc.latest_active(voice_invoice_id=invoice.id)
        if receipt is None:
            return None
        if last_bill_change is not None and utc_naive(last_bill_change) > utc_naive(receipt.created_at):
            return None  # the bill was changed after the receipt: undo that change instead
        return receipt

    # ============================================================ answers to the open question
    def answer(self, run, invoice: Invoice, pending: dict, actions: list[A.Action], raw: str) -> list[A.Action]:
        kind = pending["kind"]
        first = actions[0] if actions else None
        lang = run.lang

        if kind == "receipt_party":
            if isinstance(first, A.No):
                invoice.pending = None
                run.say("success", M.t("rc_declined", lang))
                return []
            options = pending.get("options", [])
            index = None
            if isinstance(first, A.SelectOption):
                index = first.index
            elif isinstance(first, A.Yes) and len(options) == 1:
                index = 1
            else:
                index = match_option_by_text(options, raw)
                if index is None and actions and not isinstance(first, A.Yes):
                    invoice.pending = None  # a different command: drop the question and run it
                    return actions
            if index is None or not 1 <= index <= len(options):
                run.say("question", M.t("choose_option", lang) + " " + pending["prompt"])
                run.status = "clarify"
                return []
            invoice.pending = None
            action = A.RecordReceipt(**pending["action"]).model_copy(update={"party_id": options[index - 1]["id"]})
            self.propose(run, invoice, action)
            return []

        # receipt_confirm / receipt_reverse: a yes / no question
        if isinstance(first, A.Yes):
            invoice.pending = None
            if kind == "receipt_confirm":
                self._save(run, invoice, pending["action"])
            else:
                self._reverse(run, pending["action"])
            return []
        if isinstance(first, A.No):
            invoice.pending = None
            run.say("success", M.t("rc_declined" if kind == "receipt_confirm" else "rc_reverse_declined", lang))
            return []
        if not actions or all(isinstance(a, A.SelectOption) for a in actions):  # "1" is not an answer to yes / no
            run.say("question", M.t("need_yes_no", lang) + " " + pending["prompt"])
            run.status = "confirm"
            return []
        invoice.pending = None
        return actions

    def _save(self, run, invoice: Invoice, payload: dict) -> None:
        action = A.RecordReceipt(**payload)
        party = self.db.get(Party, action.party_id) if action.party_id else None
        if party is None:
            run.say("error", M.t("rc_party_not_found", run.lang, name=action.party))
            return
        receipt = self.svc.create(party, DIRECTION[action.direction], action.amount, action.mode, action.narration,
                                  source="voice", voice_invoice_id=invoice.id)
        run.receipt_changed = True
        run.say("success", M.t("rc_saved", run.lang, number=receipt.receipt_number, party=party.name,
                               balance=self._balance(party, run.lang)))

    def _reverse(self, run, payload: dict) -> None:
        receipt = self.db.get(Receipt, uuid.UUID(payload["receipt_id"]))
        if receipt is None or receipt.status != "ACTIVE":
            run.say("error", M.t("rc_nothing_to_reverse", run.lang))
            return
        self.svc.reverse(receipt)
        party = self.db.get(Party, receipt.party_id)
        run.receipt_changed = True
        run.say("success", M.t("rc_reversed", run.lang, number=receipt.receipt_number, party=receipt.party_name,
                               balance=self._balance(party, run.lang)))
