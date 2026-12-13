"""Voice command engine: text -> structured actions -> bill changes -> short reply.

Safety rules (from the product brief):
  * never change the bill from an unclear / guessed command,
  * ask a short question when something is ambiguous (pending question lives on the invoice),
  * never save or delete without an explicit yes,
  * every successful command stores an undo snapshot.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.intelligence import actions as A
from app.intelligence.llm_parser import create_provider, parse_with_llm
from app.intelligence.master_parser import parse as master_parse, parse_location_switch
from app.intelligence.matching import match_option_by_text, match_party, match_product
from app.intelligence.normalizer import detect_language_strict, normalize
from app.intelligence.rule_parser import parse as rule_parse
from app.intelligence.rule_parser_pay import parse_receipt
from app.models import CommandLog, Invoice, InvoiceItem, Party, Product, StockBatch
from app.services import messages as M
from app.services import returns_service as R
from app.services import agent_tools as tools
from app.services import stock_service as stock
from app.services.invoice_service import RETURN_TYPES, BillError, InvoiceService
from app.services.master_voice import MasterVoice
from app.services.receipt_voice import PENDING_KINDS as RECEIPT_KINDS, ReceiptVoice
from app.services.invoice_math import d

QUESTION_KINDS = {"product", "party", "quantity", "batch"}
MONEY_PARAMS = {"limit", "outstanding", "total", "paid"}


@dataclass
class Message:
    kind: str  # success | error | question | warning
    text: str


@dataclass
class Run:
    lang: str
    messages: list[Message] = field(default_factory=list)
    changed: bool = False
    master_changed: bool = False  # a master record (product, customer, ...) was created / edited / removed
    receipt_changed: bool = False  # a receipt / payment was saved or reversed (party balances moved)
    status: str = "ok"  # ok | clarify | confirm | unclear | error | saved | deleted
    forced_product_id: int | None = None
    forced_line_id: uuid.UUID | None = None  # manual form edits name the exact bill line

    def say(self, kind: str, text: str) -> None:
        self.messages.append(Message(kind, text))


@dataclass
class Reply:
    invoice: Invoice
    messages: list[Message]
    status: str
    lang: str
    transcript: str
    normalized: str
    parser: str
    actions: list[dict]
    listen_again: bool
    master_changed: bool = False
    receipt_changed: bool = False

    @property
    def speak(self) -> str:
        return " ".join(m.text for m in self.messages)


def _f(value: Any) -> float:
    return float(value if value is not None else 0)


class VoiceEngine:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.svc = InvoiceService(db)
        self.masters = MasterVoice(db)
        self.receipts = ReceiptVoice(db)
        self._products: list[Product] | None = None

    # ================================================================== public API
    def process(self, invoice: Invoice, text: str, source: str = "voice", language: str = "auto") -> Reply:
        if invoice.status != "DRAFT":
            raise HTTPException(status_code=409, detail="This bill is already finalised. Start a new bill.")
        if language in ("auto", "en", "hi", "mr"):
            invoice.language = language
        norm = normalize(text)
        lang = self._reply_lang(invoice, language, text)
        run = Run(lang=lang)
        snapshot = self.svc.snapshot(invoice)
        invoice.highlight_line_id = None

        actions: list[A.Action] = []
        parser = "none"
        from_master = False
        if norm.text.strip():
            master = parse_receipt(norm.text, text)
            if master is None and (not invoice.pending or invoice.pending.get("kind") != "master_confirm"):
                master = master_parse(norm.text, text)
                if master is None:
                    master = self._agent_rules(invoice, text, norm.text)
                elif self._messy_master(master):
                    master = None  # rule-parsed name looks wrong ("Green Seeds In Pune With"): let the AI model read it
                if master is None and invoice.bill_type in ("SALES", "PURCHASE") and not invoice.pending:
                    switch = parse_location_switch(norm.text)
                    master = [switch] if switch else None
            if master:
                actions, parser, from_master = master, "rules", True
            else:
                parsed = rule_parse(norm.text, invoice.bill_type)
                actions, parser = parsed.actions, "rules"
            if not master and (not actions or parsed.leftovers):
                llm_actions = self._try_llm(invoice, text, norm.text)
                if llm_actions:
                    actions, parser = llm_actions, "llm"

        pending = invoice.pending
        todo = actions
        if pending:
            todo = self._answer_pending(run, invoice, pending, actions, text)
        elif actions and all(isinstance(a, (A.Yes, A.No, A.SelectOption)) for a in actions):
            todo = []  # an answer with no open question: ignore, never guess
            first = actions[0]
            if isinstance(first, A.SelectOption) and norm.text.startswith("batch") and invoice.bill_type == "SALES" and invoice.items:
                todo = [A.SetBatch(index=first.index)]  # "batch 2" => move the current line to batch #2

        if todo and isinstance(todo[0], A.Undo):
            self._undo(run, invoice)
        elif todo:
            self._execute(run, invoice, todo)
        elif not run.messages:
            run.status = "unclear"
            run.say("error", M.t("unclear", lang))

        if run.status == "ok" and run.messages and all(m.kind == "error" for m in run.messages):
            run.status = "error"
            if parser == "rules" and not from_master and not run.changed and not pending and norm.text.strip():
                retry = self._try_llm(invoice, text, norm.text)  # rules failed: let the AI model try before giving up
                if retry:
                    run = Run(lang=lang)
                    self._execute(run, invoice, retry)
                    actions, parser = retry, "llm"
                    if run.status == "ok" and run.messages and all(m.kind == "error" for m in run.messages):
                        run.status = "error"
        invoice.updated_at = datetime.now(timezone.utc)
        self._log(invoice, source, text, norm.text, norm.lang, parser, actions, run, snapshot)
        self.db.commit()
        listen_again = bool(invoice.pending) or run.status == "unclear"
        return Reply(
            invoice=invoice,
            messages=run.messages,
            status=run.status,
            lang=lang,
            transcript=text,
            normalized=norm.text,
            parser=parser,
            actions=[a.model_dump(exclude_none=True) for a in actions],
            listen_again=listen_again,
            master_changed=run.master_changed,
            receipt_changed=run.receipt_changed,
        )

    # ================================================================== manual (form) edits
    def manual(self, invoice: Invoice, action: A.Action, label: str, language: str = "auto", product_id: int | None = None,
               line_id: uuid.UUID | None = None) -> Reply:
        """Run one form-entered change through the same rules as a spoken one (stock, batches, GST, undo)."""
        if invoice.status != "DRAFT":
            raise HTTPException(status_code=409, detail="This bill is already finalised. Start a new bill.")
        lang = language if language in ("en", "hi", "mr") else "en"
        run = Run(lang=lang)
        run.forced_product_id, run.forced_line_id = product_id, line_id
        snapshot = self.svc.snapshot(invoice)
        invoice.highlight_line_id = None
        invoice.pending = None
        self._execute(run, invoice, [action])
        if run.status == "ok" and run.messages and all(m.kind == "error" for m in run.messages):
            run.status = "error"
        invoice.updated_at = datetime.now(timezone.utc)
        self._log(invoice, "typed", label, label, None, "form", [action], run, snapshot)
        self.db.commit()
        return Reply(
            invoice=invoice, messages=run.messages, status=run.status, lang=lang, transcript=label, normalized=label,
            parser="form", actions=[action.model_dump(exclude_none=True)], listen_again=False, master_changed=False,
        )

    # ================================================================== helpers
    @property
    def products(self) -> list[Product]:
        if self._products is None:
            self._products = list(self.db.scalars(select(Product).where(Product.is_active.is_(True)).order_by(Product.name)))
        return self._products

    def _parties(self, role: str) -> list[Party]:
        kind = "CUSTOMER" if role == "customer" else "SUPPLIER"
        return list(self.db.scalars(select(Party).where(Party.party_type == kind, Party.is_active.is_(True)).order_by(Party.name)))

    def _reply_lang(self, invoice: Invoice, setting: str, text: str) -> str:
        if setting in ("en", "hi", "mr"):
            return setting
        found = detect_language_strict(text)
        if found:
            return found
        last = self.db.scalars(
            select(CommandLog.detected_lang)
            .where(CommandLog.invoice_id == invoice.id, CommandLog.detected_lang.is_not(None))
            .order_by(CommandLog.created_at.desc())
            .limit(1)
        ).first()
        return last or "en"

    @staticmethod
    def _messy_master(actions: list[A.Action]) -> bool:
        first = actions[0]
        name = getattr(first, "name", "") or ""
        return bool(create_provider()) and bool(re.search(r"\b(in|with|having|at|from|called|named|who|whose)\b", name, re.I))

    _PARTY_CMD = re.compile(
        r"^(?:(?:please|ok|okay|now|no|nahi|hmm)\s+)*(?:(?:select|choose|set|pick|change|use|take|enter|put|with)\s+)?(?:the\s+)?"
        r"(?:customer|supplier|vendor|party)\s*(?:name\s+)?(?:is\s+|to\s+|as\s+|:\s*)?(?P<name>.*)$",
        re.I,
    )

    def _party_rule(self, invoice: Invoice, normalized: str) -> list[A.Action] | None:
        """'select supplier Kisan Agro' / 'customer Rahul' / bare 'select supplier' on a sales or purchase bill."""
        if invoice.bill_type not in ("SALES", "PURCHASE") or (invoice.pending or {}).get("kind") == "master_confirm":
            return None
        m = self._PARTY_CMD.match(re.sub(r"\s+", " ", normalized.strip().rstrip(".?!")))
        if not m:
            return None
        name = m.group("name").strip()
        if re.search(r"\d", name) or len(name.split()) > 6 or re.search(r"\b(?:bill|banao|sales|kharid|liye|naam|sathi|purchase)\b", name):
            return None  # a billing header ("<party> ke liye sales bill banao") is the rule parser's job
        return [A.SetParty(name=name)] if name else [A.ListParties()]

    def _agent_rules(self, invoice: Invoice, text: str, normalized: str = "") -> list[A.Action] | None:
        """Party selection, firm settings, saved-bill search and business questions."""
        party = self._party_rule(invoice, normalized or text)
        if party:
            invoice.pending = None  # choosing a party also escapes any stuck product / quantity question
            return party
        if invoice.pending:
            return None
        raw = text.strip()
        firm = tools.parse_firm_update(raw)
        if firm:
            return [firm]
        found = tools.parse_find_invoices(self.db, raw)
        if found:
            return [found]
        if tools.answer(self.db, raw) is not None:
            return [A.Ask(text=raw)]
        return None

    def _try_llm(self, invoice: Invoice, raw: str, normalized: str) -> list[A.Action]:
        provider = create_provider()
        if provider is None:
            return []
        bill = {
            "bill_type": invoice.bill_type,
            "party": invoice.party_name,
            "items": [{"product": i.product_name, "qty": float(i.quantity)} for i in invoice.items],
        }
        return parse_with_llm(
            provider, raw, normalized, bill,
            [p.name for p in self.products],
            [p.name for p in self.db.scalars(select(Party).where(Party.is_active.is_(True)))],
        )

    def _log(self, invoice, source, raw, normalized, detected, parser, actions, run: Run, snapshot) -> None:
        reply_text = " ".join(m.text for m in run.messages)
        self.db.add(
            CommandLog(
                id=uuid.uuid4(),
                invoice_id=invoice.id,
                source=source if source in ("voice", "typed") else "voice",
                raw_text=raw or "",
                normalized_text=normalized,
                detected_lang=detected if normalized else None,
                parser=parser,
                actions=[a.model_dump(exclude_none=True) for a in actions],
                result_status=run.status,
                reply_text=reply_text,
                snapshot_before=snapshot if run.changed and run.status in ("ok", "clarify") else None,
                created_at=datetime.now(timezone.utc),
            )
        )

    def _bill_error(self, run: Run, err: BillError) -> None:
        params = {k: (M.money(v) if k in MONEY_PARAMS else M.number(v)) if isinstance(v, float) else v for k, v in err.params.items()}
        run.say("error", M.t(err.key, run.lang, **params))

    @staticmethod
    def _is_return(invoice: Invoice) -> bool:
        return invoice.bill_type in RETURN_TYPES

    # ================================================================== pending questions
    def _answer_pending(self, run: Run, invoice: Invoice, pending: dict, actions: list[A.Action], raw: str) -> list[A.Action]:
        """Consume an answer to the open question. Returns the actions still to execute."""
        kind = pending.get("kind")
        first = actions[0] if actions else None
        lang = run.lang

        if kind in RECEIPT_KINDS:
            return self.receipts.answer(run, invoice, pending, actions, raw)

        if kind in QUESTION_KINDS:
            if isinstance(first, A.No):
                invoice.pending = None
                run.say("success", M.t("cancelled_question", lang))
                return []
            options = pending.get("options", [])
            index: int | None = None
            quantity: float | None = None
            if isinstance(first, A.SelectOption):
                if kind == "quantity":
                    quantity = float(first.index)
                else:
                    index = first.index
            elif isinstance(first, A.Yes) and kind in ("product", "party", "batch") and len(options) == 1:
                index = 1
            elif kind == "quantity" and isinstance(first, A.UpdateItem) and first.quantity and first.product is None:
                quantity = first.quantity
            elif kind in ("product", "party", "batch") and (not actions or isinstance(first, A.AddItem)):
                index = match_option_by_text(options, raw)
            else:
                invoice.pending = None  # a different command: drop the question and run it
                return actions

            if kind == "quantity":
                if quantity is None:
                    run.say("question", pending["prompt"])
                    run.status = "clarify"
                    return []
                action = dict(pending["action"], quantity=quantity)
                invoice.pending = None
                run.forced_product_id = action.get("product_id")
                return [A.AddItem(**{k: v for k, v in action.items() if k != "product_id"})]
            if index is None or not 1 <= index <= len(options):
                run.say("question", M.t("choose_option", lang) + " " + pending["prompt"])
                run.status = "clarify"
                return []
            chosen = options[index - 1]
            invoice.pending = None
            remaining = [A.validate_actions([r])[0] for r in pending.get("remaining", [])]
            if kind == "party":
                self._apply_party(run, invoice, self.db.get(Party, chosen["id"]))
                return remaining
            if kind == "batch":
                line = self.svc.find_item(invoice, uuid.UUID(pending["action"]["line_id"]))
                batch = self.db.get(StockBatch, chosen["id"])
                if line and batch:
                    self._apply_batch(run, invoice, line, batch)
                return remaining
            run.forced_product_id = chosen["id"]
            return A.validate_actions([pending["action"]]) + remaining

        if kind == "confirm_save":
            if isinstance(first, A.Yes):
                invoice.pending = None
                self._finalize(run, invoice)
                return []
            if isinstance(first, A.No):
                invoice.pending = None
                run.say("success", M.t("declined", lang))
                return []
            if isinstance(first, A.Save):
                return actions  # re-read the summary
            if not actions:
                run.say("question", M.t("need_yes_no", lang) + " " + pending["prompt"])
                run.status = "confirm"
                return []
            invoice.pending = None  # bill is being edited again: the confirmation no longer applies
            return actions

        if kind == "master_confirm":
            if isinstance(first, A.Yes):
                invoice.pending = None
                self.masters.execute(run, A.validate_actions([pending["action"]])[0])
                invoice.pending = None  # (a rollback inside execute can bring the old question back)
                if run.master_changed:
                    self._products = None
                return []
            if isinstance(first, A.No):
                invoice.pending = None
                run.say("success", M.t("m_declined", lang))
                return []
            if not actions:
                run.say("question", M.t("need_yes_no", lang) + " " + pending["prompt"])
                run.status = "confirm"
                return []
            invoice.pending = None
            return actions

        if kind == "confirm_delete":
            if isinstance(first, A.Yes):
                invoice.pending = None
                invoice.status = "CANCELLED"
                run.status = "deleted"
                run.say("success", M.t("deleted", lang))
                return []
            if isinstance(first, A.No):
                invoice.pending = None
                run.say("success", M.t("delete_declined", lang))
                return []
            if not actions:
                run.say("question", M.t("need_yes_no", lang) + " " + pending["prompt"])
                run.status = "confirm"
                return []
            invoice.pending = None
            return actions

        invoice.pending = None
        return actions

    # ================================================================== execution
    def _execute(self, run: Run, invoice: Invoice, actions: list[A.Action]) -> None:
        for index, action in enumerate(actions):
            if isinstance(action, (A.Yes, A.No, A.SelectOption)):
                continue
            outcome = self._dispatch(run, invoice, action, actions[index + 1 :])
            if outcome == "stop":
                break
        self.svc.recalc(invoice)

    def _dispatch(self, run: Run, invoice: Invoice, action: A.Action, rest: list[A.Action]) -> str:
        handler = {
            A.SetBillType: self._set_bill_type,
            A.SetParty: self._set_party,
            A.AddItem: self._add_item,
            A.UpdateItem: self._update_item,
            A.RemoveItem: self._remove_item,
            A.ClearDiscount: self._clear_discount,
            A.SetFreight: self._set_freight,
            A.Save: self._save,
            A.CancelBill: self._cancel_bill,
            A.SetBatch: self._set_batch,
            A.SetTaxType: self._set_tax_type,
            A.SetRateType: self._set_rate_type,
            A.SetPayment: self._set_payment,
            A.SetPostage: self._set_postage,
            A.SetBillDiscount: self._set_bill_discount,
            A.SetNarration: self._set_narration,
            A.SetRoundOff: self._set_round_off,
            A.StartReturn: self._start_return,
            A.MasterAdd: self._master,
            A.MasterUpdate: self._master,
            A.MasterDelete: self._master,
            A.MasterStock: self._master,
            A.SetLocation: self._set_location,
            A.ListParties: self._list_parties,
            A.Ask: self._ask_question,
            A.FirmUpdate: self._master,
            A.FindInvoices: self._find_invoices,
            A.RecordReceipt: self._record_receipt,
            A.ReverseReceipt: self._reverse_receipt,
        }.get(type(action))
        if handler is None:
            if isinstance(action, A.Undo):
                self._undo(run, invoice)
            return "continue"
        return handler(run, invoice, action, rest)

    # ---- header ------------------------------------------------------------------
    def _set_bill_type(self, run: Run, invoice: Invoice, action: A.SetBillType, rest) -> str:
        if invoice.bill_type != action.bill_type:
            if invoice.items or self._is_return(invoice):
                run.say("error", M.t("switch_blocked", run.lang))
                return "stop"
            invoice.bill_type = action.bill_type
            invoice.location_id = self.svc.default_location_id(action.bill_type)
            invoice.party_id = invoice.party_name = None  # customer vs supplier lists differ
        run.changed = True
        run.say("success", M.t(f"type_{action.bill_type}", run.lang))
        return "continue"

    def _set_party(self, run: Run, invoice: Invoice, action: A.SetParty, rest) -> str:
        if self._is_return(invoice):
            run.say("error", M.t("unchanged", run.lang))
            return "stop"
        role = "customer" if invoice.bill_type == "SALES" else "supplier"
        decision = match_party(self._parties(role), action.name)
        if decision.kind == "match":
            self._apply_party(run, invoice, decision.entity)
            return "continue"
        if decision.kind in ("ambiguous", "suggest"):
            options = [{"index": i, "id": m.entity.id, "label": self._party_label(m.entity)} for i, m in enumerate(decision.matches, 1)]
            prompt = M.t(
                "ask_party" if decision.kind == "ambiguous" else "suggest_party",
                run.lang,
                role=M.role_word(role, run.lang),
                options=M.options_text([o["label"] for o in options], run.lang) if decision.kind == "ambiguous" else options[0]["label"],
            )
            self._ask(run, invoice, "party", prompt, options, action, rest)
            return "stop"
        run.say("error", M.t("party_not_found", run.lang, role=M.role_word(role, run.lang), hint=action.name))
        return "stop"

    @staticmethod
    def _party_label(party: Party) -> str:
        return f"{party.name} ({party.city})" if party.city else party.name

    def _apply_party(self, run: Run, invoice: Invoice, party: Party | None) -> None:
        if party is None:
            return
        self.svc.set_party(invoice, party)
        run.changed = True
        role = "customer" if party.party_type == "CUSTOMER" else "supplier"
        run.say("success", M.t(f"party_{role}", run.lang, name=party.name))

    def _master(self, run: Run, invoice: Invoice, action: A.Action, rest) -> str:
        self.masters.propose(run, invoice, action)
        return "stop"

    def _list_parties(self, run: Run, invoice: Invoice, action: A.ListParties, rest) -> str:
        if self._is_return(invoice):
            run.say("error", M.t("unchanged", run.lang))
            return "stop"
        role = "customer" if invoice.bill_type == "SALES" else "supplier"
        parties = self._parties(role)
        if not parties:
            run.say("error", M.t("party_not_found", run.lang, role=M.role_word(role, run.lang), hint=""))
            return "stop"
        options = [{"index": i, "id": p.id, "label": self._party_label(p)} for i, p in enumerate(parties, 1)]
        prompt = M.t("ask_party", run.lang, role=M.role_word(role, run.lang), options=M.options_text([o["label"] for o in options[:5]], run.lang))
        self._ask(run, invoice, "party", prompt, options, action, rest)  # all parties stay matchable by name; five are read out
        return "stop"

    def _ask_question(self, run: Run, invoice: Invoice, action: A.Ask, rest) -> str:
        answer = tools.answer(self.db, action.text)
        run.say("success" if answer else "error", answer or M.t("unclear", run.lang))
        return "stop"

    def _record_receipt(self, run: Run, invoice: Invoice, action: A.RecordReceipt, rest) -> str:
        self.receipts.propose(run, invoice, action)
        return "stop"

    def _reverse_receipt(self, run: Run, invoice: Invoice, action: A.ReverseReceipt, rest) -> str:
        self.receipts.propose_reverse(run, invoice, action)
        return "stop"

    def _find_invoices(self, run: Run, invoice: Invoice, action: A.FindInvoices, rest) -> str:
        run.say("success", tools.find_invoices(self.db, action))
        return "stop"

    def _set_location(self, run: Run, invoice: Invoice, action: A.SetLocation, rest) -> str:
        if self._is_return(invoice) or invoice.items:
            run.say("error", M.t("location_switch_blocked", run.lang))
            return "stop"
        locations = self.masters.svc.list_locations()
        decision = match_party(locations, action.name)
        if decision.kind != "match":
            run.say("error", M.t("location_not_found", run.lang, name=action.name))
            return "stop"
        invoice.location_id = decision.entity.id
        run.changed = True
        run.say("success", M.t("m_location_set", run.lang, name=decision.entity.name))
        return "continue"

    def _set_tax_type(self, run: Run, invoice: Invoice, action: A.SetTaxType, rest) -> str:
        if self._is_return(invoice):
            run.say("error", M.t("unchanged", run.lang))
            return "stop"
        invoice.tax_type = action.tax_type
        run.changed = True
        run.say("success", M.t("tax_type_set", run.lang, label=M.tax_label(action.tax_type, run.lang)))
        return "continue"

    def _set_rate_type(self, run: Run, invoice: Invoice, action: A.SetRateType, rest) -> str:
        invoice.rate_type = action.rate_type
        run.changed = True
        run.say("success", M.t("rate_type_set", run.lang, label=M.rate_label(action.rate_type, run.lang)))
        return "continue"

    def _set_payment(self, run: Run, invoice: Invoice, action: A.SetPayment, rest) -> str:
        if self._is_return(invoice):
            run.say("error", M.t("unchanged", run.lang))
            return "stop"
        self.svc.recalc(invoice)
        grand = d(invoice.grand_total)
        if action.bank is not None:
            invoice.bank_paid = action.bank
        if action.bank_mode:
            invoice.bank_mode = action.bank_mode.upper()
        if action.cash is not None:
            invoice.cash_paid = action.cash
        mode = action.mode
        if mode is None and (action.cash is not None or action.bank is not None):
            mode = "CREDIT" if d(invoice.cash_paid) + d(invoice.bank_paid) < grand else "CASH"
        if mode == "CREDIT" and action.cash is None and invoice.pay_mode == "CASH":
            invoice.cash_paid = 0  # "udhaar": nothing paid unless an amount was spoken
        if mode:
            invoice.pay_mode = mode
        if invoice.pay_mode == "CASH" and action.bank is None and action.cash is None and mode == "CASH":
            invoice.bank_paid = 0
        self.svc.recalc(invoice)
        parts = []
        if d(invoice.cash_paid) > 0:
            parts.append(M.t("pay_cash", run.lang, v=M.money(_f(invoice.cash_paid))))
        if d(invoice.bank_paid) > 0:
            parts.append(M.t("pay_bank", run.lang, v=M.money(_f(invoice.bank_paid))))
        if d(invoice.credit_amount) > 0:
            parts.append(M.t("pay_credit", run.lang, v=M.money(_f(invoice.credit_amount))))
        run.changed = True
        run.say("success", M.t("payment_set", run.lang, text=", ".join(parts) or M.money(0)))
        return "continue"

    def _set_postage(self, run: Run, invoice: Invoice, action: A.SetPostage, rest) -> str:
        invoice.postage = action.amount
        run.changed = True
        run.say("success", M.t("postage_set", run.lang, amount=M.money(action.amount)))
        return "continue"

    def _set_freight(self, run: Run, invoice: Invoice, action: A.SetFreight, rest) -> str:
        invoice.freight = action.amount
        run.changed = True
        key = "freight_cleared" if action.amount == 0 else "freight_set"
        run.say("success", M.t(key, run.lang, amount=M.money(action.amount)))
        self.svc.recalc(invoice)
        return "continue"

    def _set_bill_discount(self, run: Run, invoice: Invoice, action: A.SetBillDiscount, rest) -> str:
        self.svc.recalc(invoice)
        base = d(invoice.taxable_total) + d(invoice.gst_total)
        amount = action.amount if action.amount is not None else float(base * d(action.pct or 0) / 100)
        invoice.gross_bill_discount = round(min(amount, float(base)), 2)
        run.changed = True
        run.say("success", M.t("bill_discount_set", run.lang, amount=M.money(invoice.gross_bill_discount)))
        return "continue"

    def _set_narration(self, run: Run, invoice: Invoice, action: A.SetNarration, rest) -> str:
        invoice.narration = action.text.strip() or None
        run.changed = True
        run.say("success", M.t("narration_set", run.lang))
        return "continue"

    def _set_round_off(self, run: Run, invoice: Invoice, action: A.SetRoundOff, rest) -> str:
        invoice.round_off_manual = action.amount
        run.changed = True
        if action.amount is None:
            run.say("success", M.t("round_off_auto", run.lang))
        else:
            run.say("success", M.t("round_off_set", run.lang, amount=M.money(action.amount)))
        return "continue"

    # ---- questions -------------------------------------------------------------------
    def _ask(self, run: Run, invoice: Invoice, kind: str, prompt: str, options: list[dict], action: A.Action, rest: list[A.Action]) -> None:
        invoice.pending = {
            "kind": kind,
            "prompt": prompt,
            "options": options,
            "action": action.model_dump(exclude_none=True),
            "remaining": [r.model_dump(exclude_none=True) for r in rest],
        }
        run.status = "clarify"
        run.say("question", prompt)

    # ---- items ----------------------------------------------------------------------------
    def _resolve_catalog_product(self, run: Run, invoice: Invoice, action, rest) -> tuple[Product | None, str]:
        """Return (product, outcome). outcome is 'ok', or 'stop' when we asked / failed."""
        if run.forced_product_id:
            product_id, run.forced_product_id = run.forced_product_id, None
            return self.db.get(Product, product_id), "ok"
        decision, _ = match_product(self.products, action.product, getattr(action, "size_hint", None))
        if decision.kind == "match":
            return decision.entity, "ok"
        if decision.kind in ("ambiguous", "suggest"):
            options = [{"index": i, "id": m.entity.id, "label": m.entity.name} for i, m in enumerate(decision.matches, 1)]
            if decision.kind == "ambiguous":
                prompt = M.t("ask_product", run.lang, options=M.options_text([o["label"] for o in options], run.lang))
            else:
                prompt = M.t("suggest_product", run.lang, options=" / ".join(o["label"] for o in options))
            self._ask(run, invoice, "product", prompt, options, action, rest)
            return None, "stop"
        run.say("error", M.t("product_not_found", run.lang, hint=action.product))
        return None, "stop"

    def _default_rate(self, invoice: Invoice, product: Product, batch: StockBatch | None) -> float:
        if invoice.bill_type == "SALES" and batch is not None:
            by_type = {
                "CASH": batch.sale_rate_cash, "CREDIT": batch.sale_rate_credit,
                "OUTLET": batch.sale_rate_outlet, "MRP": batch.mrp,
            }
            return _f(by_type.get(invoice.rate_type)) or _f(product.sale_price)
        return _f(product.purchase_price)

    @staticmethod
    def _expiry(value: str | None) -> date | None:
        try:
            return date.fromisoformat(value) if value else None
        except ValueError:
            return None

    def _add_item(self, run: Run, invoice: Invoice, action: A.AddItem, rest) -> str:
        if self._is_return(invoice):
            run.say("error", M.t("no_return_items", run.lang))
            return "stop"
        product, outcome = self._resolve_catalog_product(run, invoice, action, rest)
        if product is None:
            return "stop"
        quantity = action.quantity
        if quantity is None and action.size_hint:
            # "1.5 kg nexa" where 1.5kg is not a pack size => it was a quantity
            matched_size = any(action.size_hint.replace(" ", "") in p.name.lower().replace(" ", "") for p in self.products)
            number = "".join(c for c in action.size_hint if c.isdigit() or c == ".")
            if not matched_size and number:
                quantity = float(number)
        if quantity is None:
            payload = action.model_dump(exclude_none=True) | {"product_id": product.id}
            invoice.pending = {
                "kind": "quantity",
                "prompt": M.t("need_quantity", run.lang, product=product.name),
                "options": [],
                "action": payload,
                "remaining": [r.model_dump(exclude_none=True) for r in rest],
            }
            run.status = "clarify"
            run.say("question", invoice.pending["prompt"])
            return "stop"
        if invoice.bill_type == "SALES":
            return self._add_sales_line(run, invoice, product, quantity, action)
        return self._add_purchase_line(run, invoice, product, quantity, action)

    def _add_sales_line(self, run: Run, invoice: Invoice, product: Product, quantity: float, action: A.AddItem) -> str:
        stocks = stock.batches_for_product(self.db, product.id, invoice.items, location_id=invoice.location_id)
        alloc = stock.allocate(stocks, d(quantity))
        if alloc.shortfall > 0:
            if alloc.all_expired:
                run.say("error", M.t("all_expired", run.lang, product=product.name))
            elif not stocks:
                run.say("error", M.t("no_batch", run.lang, product=product.name))
            else:
                free_now = sum((s.available for s in stock.sellable(stocks)), Decimal(0))
                run.say("error", M.t("insufficient_stock", run.lang, product=product.name, stock=M.number(_f(free_now))))
            return "stop"
        for batch_stock, take in alloc.lines:
            batch_stock.reserved += take
        free_alloc = stock.allocate(stocks, d(action.free_qty or 0)) if action.free_qty else None
        if free_alloc and free_alloc.shortfall > 0:
            run.say("error", M.t("insufficient_stock", run.lang, product=product.name, stock=M.number(_f(sum((s.available for s in stock.sellable(stocks)), Decimal(0))))))
            return "stop"

        merged_existing = False
        total_billed = Decimal(0)
        first_line: InvoiceItem | None = None
        planned: list[tuple[stock.BatchStock, Decimal, Decimal]] = [(s, t, Decimal(0)) for s, t in alloc.lines]
        for s, t in (free_alloc.lines if free_alloc else []):
            for idx, (bs, bq, bf) in enumerate(planned):
                if bs.batch.id == s.batch.id:
                    planned[idx] = (bs, bq, bf + t)
                    break
            else:
                planned.append((s, Decimal(0), t))
        for batch_stock, take, free in planned:
            batch = batch_stock.batch
            existing = next((i for i in invoice.items if i.product_id == product.id and i.batch_id == batch.id), None)
            if existing:
                existing.quantity = d(existing.quantity) + take
                existing.free_qty = d(existing.free_qty) + free
                if action.rate is not None:
                    existing.rate = action.rate
                if action.gst is not None:
                    existing.gst_rate = action.gst
                if action.discount is not None:
                    existing.discount_pct = action.discount
                line, merged_existing = existing, True
            else:
                rate = action.rate if action.rate is not None else self._default_rate(invoice, product, batch)
                line = self.svc.add_item(
                    invoice, product, _f(take), rate, gst=action.gst, discount=action.discount,
                    batch_id=batch.id, batch_no=batch.batch_no, mfg_date=batch.mfg_date, exp_date=batch.exp_date,
                    mrp=batch.mrp, free_qty=_f(free), scheme_pct=action.scheme or 0,
                )
            total_billed += take
            first_line = first_line or line
            invoice.current_line_id = invoice.highlight_line_id = line.id
            if _f(line.rate) < _f(batch.purchase_rate):
                run.say("warning", M.t("below_cost", run.lang, product=product.name))
        run.changed = True
        qty_txt = M.qty_text(_f(total_billed), product.unit, run.lang)
        if merged_existing:
            on_bill = sum(_f(i.quantity) for i in invoice.items if i.product_id == product.id)
            run.say("success", M.t("added_more", run.lang, product=product.name, qty=qty_txt, total=M.qty_text(on_bill, product.unit, run.lang)))
        else:
            run.say("success", M.t("added", run.lang, product=product.name, qty=qty_txt))
        self.svc.recalc(invoice)
        return "continue"

    def _add_purchase_line(self, run: Run, invoice: Invoice, product: Product, quantity: float, action: A.AddItem) -> str:
        batch_no = (action.batch_no or "").upper() or None
        existing = next((i for i in invoice.items if i.product_id == product.id and (i.batch_no or None) == batch_no), None)
        if existing:
            existing.quantity = _f(existing.quantity) + quantity
            for attr, val in (("rate", action.rate), ("gst_rate", action.gst), ("discount_pct", action.discount),
                              ("mrp", action.mrp), ("scheme_pct", action.scheme)):
                if val is not None:
                    setattr(existing, attr, val)
            if action.free_qty:
                existing.free_qty = _f(existing.free_qty) + action.free_qty
            if action.expiry:
                existing.exp_date = self._expiry(action.expiry)
            line = existing
            on_bill = sum(_f(i.quantity) for i in invoice.items if i.product_id == product.id)
            run.say("success", M.t("added_more", run.lang, product=product.name, qty=M.qty_text(quantity, product.unit, run.lang),
                                   total=M.qty_text(on_bill, product.unit, run.lang)))
        else:
            latest = self.db.scalars(select(StockBatch).where(StockBatch.product_id == product.id).order_by(StockBatch.id.desc())).first()
            mrp = action.mrp if action.mrp is not None else (_f(latest.mrp) if latest else _f(product.sale_price))
            rate = action.rate if action.rate is not None else self._default_rate(invoice, product, None)
            line = self.svc.add_item(
                invoice, product, quantity, rate, gst=action.gst, discount=action.discount,
                batch_no=batch_no, exp_date=self._expiry(action.expiry), mrp=mrp,
                free_qty=action.free_qty or 0, scheme_pct=action.scheme or 0,
            )
            run.say("success", M.t("added", run.lang, product=product.name, qty=M.qty_text(quantity, product.unit, run.lang)))
        invoice.current_line_id = invoice.highlight_line_id = line.id
        run.changed = True
        self.svc.recalc(invoice)
        return "continue"

    def _target_line(self, run: Run, invoice: Invoice, action, rest) -> tuple[InvoiceItem | None, str]:
        """Which bill line does this edit refer to?"""
        if not invoice.items:
            run.say("error", M.t("no_items", run.lang))
            return None, "stop"
        if run.forced_line_id:
            line_id, run.forced_line_id = run.forced_line_id, None
            line = self.svc.find_item(invoice, line_id)
            return line, "ok" if line else "stop"
        if run.forced_product_id:
            product_id, run.forced_product_id = run.forced_product_id, None
            line = next((i for i in invoice.items if i.product_id == product_id), None)
            return line, "ok" if line else "stop"
        if action.product:
            on_bill = [p for p in self.products if any(i.product_id == p.id for i in invoice.items)]
            decision, _ = match_product(on_bill, action.product, getattr(action, "size_hint", None))
            if decision.kind == "match":
                matches = [i for i in invoice.items if i.product_id == decision.entity.id]
                return matches[-1], "ok"  # several batch lines: the latest one
            if decision.kind in ("ambiguous", "suggest"):
                options = [{"index": i, "id": m.entity.id, "label": m.entity.name} for i, m in enumerate(decision.matches, 1)]
                prompt = M.t("ask_product", run.lang, options=M.options_text([o["label"] for o in options], run.lang))
                self._ask(run, invoice, "product", prompt, options, action, rest)
                return None, "stop"
            catalog, _ = match_product(self.products, action.product)
            if catalog.kind in ("match", "ambiguous", "suggest") and catalog.matches:
                run.say("error", M.t("item_not_on_bill", run.lang, product=catalog.matches[0].entity.name))
            else:
                run.say("error", M.t("product_not_found", run.lang, hint=action.product))
            return None, "stop"
        line = self.svc.find_item(invoice, invoice.current_line_id) or invoice.items[-1]
        return line, "ok"

    def _check_line_stock(self, run: Run, invoice: Invoice, line: InvoiceItem, qty: float, free: float) -> bool:
        """Selling more than the batch holds is refused (SoulAgro: quantity + free must fit the batch)."""
        if invoice.bill_type != "SALES" or not line.batch_id:
            return True
        others = [i for i in invoice.items if i.id != line.id]
        for s in stock.batches_for_product(self.db, line.product_id, others, location_id=invoice.location_id):
            if s.batch.id == line.batch_id and d(qty) + d(free) > s.available:
                run.say("error", M.t("insufficient_stock", run.lang, product=line.product_name, stock=M.number(_f(s.available))))
                return False
        return True

    def _update_item(self, run: Run, invoice: Invoice, action: A.UpdateItem, rest) -> str:
        line, outcome = self._target_line(run, invoice, action, rest)
        if line is None:
            return "stop"
        name = line.product_name
        is_return = self._is_return(invoice)
        purchase = invoice.bill_type == "PURCHASE"
        locked = any(v is not None for v in (action.rate, action.gst, action.discount, action.discount_amount, action.free_qty,
                                              action.scheme, action.mrp, action.batch_no, action.expiry))
        if is_return and locked:
            run.say("error", M.t("unchanged", run.lang))
            return "stop"
        new_qty = action.quantity if action.quantity is not None else _f(line.quantity)
        new_free = action.free_qty if action.free_qty is not None else _f(line.free_qty)
        if action.quantity is not None or action.free_qty is not None:
            if is_return:
                original = self.db.get(InvoiceItem, line.ref_item_id) if line.ref_item_id else None
                left = _f(R.returnable_left(line, original))
                if new_qty > left:
                    run.say("error", M.t("return_exceeds", run.lang, product=name, max=M.number(left)))
                    return "stop"
            elif not self._check_line_stock(run, invoice, line, new_qty, new_free):
                return "stop"
        if action.quantity is not None:
            line.quantity = action.quantity
            run.say("success", M.t("qty_set", run.lang, product=name, qty=M.qty_text(action.quantity, line.unit, run.lang)))
        if action.rate is not None:
            line.rate = action.rate
            run.say("success", M.t("rate_set", run.lang, product=name, rate=M.money(action.rate)))
            if invoice.bill_type == "SALES" and line.batch_id:
                batch = self.db.get(StockBatch, line.batch_id)
                if batch and action.rate < _f(batch.purchase_rate):
                    run.say("warning", M.t("below_cost", run.lang, product=name))
        if action.gst is not None:
            line.gst_rate = action.gst
            run.say("success", M.t("gst_set", run.lang, product=name, gst=M.number(action.gst)))
        if action.discount is not None:
            line.discount_pct = action.discount
            run.say("success", M.t("discount_set", run.lang, product=name, discount=M.number(action.discount)))
        elif action.discount_amount is not None:
            gross = float(line.quantity) * float(line.rate)
            pct = min(100.0, round(action.discount_amount / gross * 100, 2)) if gross else 0
            line.discount_pct = pct
            run.say("success", M.t("discount_set", run.lang, product=name, discount=M.number(pct)))
        if action.free_qty is not None:
            line.free_qty = action.free_qty
            run.say("success", M.t("field_set", run.lang, product=name, field=M.field_label("free_qty", run.lang), value=M.number(action.free_qty)))
        if action.scheme is not None:
            line.scheme_pct = action.scheme
            run.say("success", M.t("field_set", run.lang, product=name, field=M.field_label("scheme", run.lang), value=f"{M.number(action.scheme)}%"))
        if action.mrp is not None:
            line.mrp = action.mrp
            run.say("success", M.t("field_set", run.lang, product=name, field=M.field_label("mrp", run.lang), value=f"₹{M.money(action.mrp)}"))
        if (action.batch_no or action.expiry) and not purchase:
            run.say("error", M.t("unchanged", run.lang))
            return "stop"
        if action.batch_no:
            line.batch_no = action.batch_no.upper()
            run.say("success", M.t("field_set", run.lang, product=name, field=M.field_label("batch_no", run.lang), value=line.batch_no))
        if action.expiry:
            expiry = self._expiry(action.expiry)
            line.exp_date = expiry
            run.say("success", M.t("field_set", run.lang, product=name, field=M.field_label("expiry", run.lang),
                                   value=expiry.strftime("%m/%Y") if expiry else action.expiry))
        if not any(v is not None for v in (action.quantity, action.rate, action.gst, action.discount, action.discount_amount,
                                           action.free_qty, action.scheme, action.mrp, action.batch_no, action.expiry)):
            run.say("error", M.t("unchanged", run.lang))
            return "stop"
        invoice.current_line_id = invoice.highlight_line_id = line.id
        run.changed = True
        self.svc.recalc(invoice)
        return "continue"

    def _remove_item(self, run: Run, invoice: Invoice, action: A.RemoveItem, rest) -> str:
        if action.line == "last" and not action.product and invoice.items:
            line = invoice.items[-1]
        else:
            line, outcome = self._target_line(run, invoice, action, rest)
            if line is None:
                return "stop"
        name = line.product_name
        self.svc.remove_item(invoice, line)
        run.changed = True
        run.say("success", M.t("removed", run.lang, product=name))
        return "continue"

    def _clear_discount(self, run: Run, invoice: Invoice, action: A.ClearDiscount, rest) -> str:
        if not invoice.items:
            run.say("error", M.t("no_items", run.lang))
            return "stop"
        if self._is_return(invoice):
            run.say("error", M.t("unchanged", run.lang))
            return "stop"
        if action.product:
            line, outcome = self._target_line(run, invoice, action, rest)
            if line is None:
                return "stop"
            targets = [line]
            invoice.highlight_line_id = line.id
        else:
            targets = list(invoice.items)
        if not any(float(t.discount_pct) for t in targets) and not (not action.product and _f(invoice.gross_bill_discount)):
            run.say("error", M.t("unchanged", run.lang))
            return "stop"
        for line in targets:
            line.discount_pct = 0
        if not action.product:
            invoice.gross_bill_discount = 0
        run.changed = True
        run.say("success", M.t("discount_cleared", run.lang))
        self.svc.recalc(invoice)
        return "continue"

    # ---- batches (sales) -------------------------------------------------------------------------
    def _batch_label(self, s: stock.BatchStock, lang: str) -> str:
        exp = "-" if s.batch.exp_date == stock.NO_EXPIRY else s.batch.exp_date.strftime("%m/%Y")
        return M.t("batch_label", lang, batch=s.batch.batch_no, exp=exp, stock=M.number(_f(s.available)))

    def _set_batch(self, run: Run, invoice: Invoice, action: A.SetBatch, rest) -> str:
        if invoice.bill_type != "SALES":
            run.say("error", M.t("unchanged", run.lang))
            return "stop"
        line, outcome = self._target_line(run, invoice, action, rest)
        if line is None:
            return "stop"
        others = [i for i in invoice.items if i.id != line.id]
        options_src = [s for s in stock.batches_for_product(self.db, line.product_id, others, location_id=invoice.location_id) if not s.expired and s.available > 0]
        if not options_src:
            run.say("error", M.t("no_batch", run.lang, product=line.product_name))
            return "stop"
        chosen = None
        if action.batch_no:
            chosen = next((s for s in options_src if s.batch.batch_no.upper() == action.batch_no.upper()), None)
        elif action.index and action.index <= len(options_src):
            chosen = options_src[action.index - 1]
        if chosen is not None:
            self._apply_batch(run, invoice, line, chosen.batch)
            return "continue"
        options = [{"index": i, "id": s.batch.id, "label": self._batch_label(s, run.lang)} for i, s in enumerate(options_src, 1)]
        prompt = M.t("ask_batch", run.lang, options=M.options_text([o["label"] for o in options], run.lang))
        invoice.pending = {
            "kind": "batch", "prompt": prompt, "options": options,
            "action": {"type": "set_batch", "line_id": str(line.id)},
            "remaining": [r.model_dump(exclude_none=True) for r in rest],
        }
        run.status = "clarify"
        run.say("question", prompt)
        return "stop"

    def _apply_batch(self, run: Run, invoice: Invoice, line: InvoiceItem, batch: StockBatch) -> None:
        others = [i for i in invoice.items if i.id != line.id]
        for s in stock.batches_for_product(self.db, line.product_id, others, location_id=invoice.location_id):
            if s.batch.id == batch.id and d(line.quantity) + d(line.free_qty) > s.available:
                run.say("error", M.t("insufficient_stock", run.lang, product=line.product_name, stock=M.number(_f(s.available))))
                return
        line.batch_id, line.batch_no, line.exp_date, line.mfg_date, line.mrp = batch.id, batch.batch_no, batch.exp_date, batch.mfg_date, batch.mrp
        invoice.current_line_id = invoice.highlight_line_id = line.id
        run.changed = True
        self.svc.recalc(invoice)
        run.say("success", M.t("batch_set", run.lang, product=line.product_name, batch=batch.batch_no))

    # ---- returns ------------------------------------------------------------------------------------
    def _start_return(self, run: Run, invoice: Invoice, action: A.StartReturn, rest) -> str:
        if invoice.items or self._is_return(invoice):
            run.say("error", M.t("switch_blocked", run.lang))
            return "stop"
        original = None
        hint = action.bill_number or action.party or ""
        if action.bill_number:
            original = R.find_saved_bill(self.db, action.bill_number)
        elif action.party:
            parties = self._parties("customer") + self._parties("supplier")
            decision = match_party(parties, action.party)
            if decision.kind in ("match", "suggest") and decision.matches:
                prefer = "PURCHASE" if invoice.bill_type == "PURCHASE" else "SALES"
                original = R.latest_saved_bill_for_party(self.db, decision.entity.id, prefer)
        else:
            run.say("question", M.t("return_which_bill", run.lang))
            run.status = "clarify"
            return "stop"
        if original is None:
            run.say("error", M.t("return_bill_not_found", run.lang, hint=hint))
            return "stop"
        try:
            R.start_return(self.svc, invoice, original)
        except BillError as err:
            self._bill_error(run, err)
            return "stop"
        run.changed = True
        run.say("success", M.t(f"type_{invoice.bill_type}", run.lang))
        run.say("success", M.t("return_started", run.lang, number=original.bill_number))
        return "continue"

    # ---- save / delete ---------------------------------------------------------------------
    def _pay_suffix(self, invoice: Invoice, lang: str) -> str:
        if invoice.bill_type in RETURN_TYPES or d(invoice.credit_amount) <= 0:
            return ""
        parts = []
        if d(invoice.cash_paid) > 0:
            parts.append(M.t("pay_cash", lang, v=M.money(_f(invoice.cash_paid))))
        if d(invoice.bank_paid) > 0:
            parts.append(M.t("pay_bank", lang, v=M.money(_f(invoice.bank_paid))))
        parts.append(M.t("pay_credit", lang, v=M.money(_f(invoice.credit_amount))))
        return M.t("pay_suffix", lang, text=", ".join(parts))

    def _summary(self, invoice: Invoice, lang: str) -> str:
        party = invoice.party_name or M.t("no_party", lang)
        return M.t(
            "confirm_summary", lang,
            party=party, items=M.items_text(len(invoice.items), lang), total=M.money(float(invoice.grand_total)),
            pay=self._pay_suffix(invoice, lang),
        )

    def _save(self, run: Run, invoice: Invoice, action: A.Save, rest) -> str:
        if not invoice.items:
            run.say("error", M.t("no_items", run.lang))
            return "stop"
        if invoice.bill_type == "PURCHASE" and not invoice.party_id:
            run.say("error", M.t("need_party_PURCHASE", run.lang))
            return "stop"
        self.svc.recalc(invoice)
        try:  # surface stock / payment / credit-limit problems BEFORE asking for confirmation
            self.svc.validate_for_save(invoice)
        except BillError as err:
            self._bill_error(run, err)
            return "stop"
        prompt = self._summary(invoice, run.lang)
        invoice.pending = {"kind": "confirm_save", "prompt": prompt, "options": [], "action": {}, "remaining": []}
        run.status = "confirm"
        run.say("question", prompt)
        return "stop"

    def _finalize(self, run: Run, invoice: Invoice) -> None:
        try:
            self.svc.finalize(invoice)
        except BillError as err:
            self.db.rollback()
            invoice = self.svc.get(invoice.id)
            self._bill_error(run, err)
            return
        run.changed = False  # a saved bill cannot be undone
        run.status = "saved"
        run.say("success", M.t("saved", run.lang, number=invoice.bill_number, total=M.money(float(invoice.grand_total))))

    def _cancel_bill(self, run: Run, invoice: Invoice, action: A.CancelBill, rest) -> str:
        prompt = M.t("confirm_delete", run.lang)
        invoice.pending = {"kind": "confirm_delete", "prompt": prompt, "options": [], "action": {}, "remaining": []}
        run.status = "confirm"
        run.say("question", prompt)
        return "stop"

    # ---- undo ----------------------------------------------------------------------------------
    def _undo(self, run: Run, invoice: Invoice) -> None:
        log = self.db.scalars(
            select(CommandLog)
            .where(CommandLog.invoice_id == invoice.id, CommandLog.undone.is_(False), CommandLog.snapshot_before.is_not(None))
            .order_by(CommandLog.created_at.desc())
            .limit(1)
        ).first()
        receipt = self.receipts.undo_target(invoice, log.created_at if log else None)
        if receipt is not None:  # the last thing done here was saving a receipt: offer to reverse it
            self.receipts.ask_reverse(run, invoice, receipt)
            return
        if log is None:
            run.say("error", M.t("nothing_to_undo", run.lang))
            return
        self.svc.restore(invoice, log.snapshot_before)
        log.undone = True
        invoice.highlight_line_id = None
        run.say("success", M.t("undone", run.lang))
