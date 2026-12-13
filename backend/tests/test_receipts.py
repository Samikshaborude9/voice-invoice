"""Udhaar by voice: money received / paid, read-back + yes, "which one?", advances, reversal, balances."""

import pytest

from app.intelligence.normalizer import normalize
from app.intelligence.rule_parser_pay import parse_receipt
from tests.conftest import Bill

API = "/api/v1"


def make_party(client, name: str, party_type: str = "CUSTOMER", opening: float = 0) -> dict:
    res = client.post(f"{API}/parties", json={"name": name, "party_type": party_type, "opening_balance": opening})
    assert res.status_code == 201, res.text
    return res.json()


def owed(client, party_id: int) -> float:
    return client.get(f"{API}/parties/{party_id}/outstanding").json()["outstanding"]


def receipts_of(client, party_id: int) -> list[dict]:
    return client.get(f"{API}/receipts", params={"party_id": party_id}).json()


# ------------------------------------------------------------------------------------------- parser
@pytest.mark.parametrize(
    "text, direction, party, amount, mode",
    [
        ("Ramesh ne 500 diye", "received", "ramesh", 500, "CASH"),
        ("Rahul se 1000 mile", "received", "rahul", 1000, "CASH"),
        ("Ramesh 500 jama", "received", "ramesh", 500, "CASH"),
        ("Ramesh ji ne 500 jama kiye", "received", "ramesh", 500, "CASH"),
        ("Supplier Patil ko 2000 diye", "paid", "patil", 2000, "CASH"),
        ("Rahul ne pachaas rupaye upi se diye", "received", "rahul", 50, "UPI"),
        ("vanita ne don she rupaye diye", "received", "vanita", 200, "CASH"),
        ("Amit se 1200 bank se mile", "received", "amit", 1200, "BANK"),
        ("Kisan Agro ko 5,000 cheque se diye", "paid", "kisan agro", 5000, "BANK"),
        ("received 500 from Rahul", "received", "rahul", 500, "CASH"),
        ("paid 2000 to Patil Fertilizers", "paid", "patil fertilizers", 2000, "CASH"),
        ("Rahul paid 500 by upi", "received", "rahul", 500, "UPI"),
        ("राहुल ने पाँच सौ दिए", "received", None, 500, "CASH"),
        ("राहुलने 500 रुपये दिले", "received", None, 500, "CASH"),
        ("राहुल कडून 500 मिळाले", "received", None, 500, "CASH"),
        ("पाटीलला 2000 दिले", "paid", None, 2000, "CASH"),
    ],
)
def test_parser_reads_receipts(text, direction, party, amount, mode):
    actions = parse_receipt(normalize(text).text, text)
    assert actions and actions[0].type == "record_receipt", text
    a = actions[0]
    assert (a.direction, a.amount, a.mode) == (direction, amount, mode)
    if party:
        assert a.party == party


@pytest.mark.parametrize("text", ["urea 5 bag", "Rahul ko 5 urea diye", "rahul ko 2 bag dap", "cash 500 bank 300", "bill cancel karo", "undo", "save karo"])
def test_parser_leaves_bill_commands_alone(text):
    assert parse_receipt(normalize(text).text, text) is None


@pytest.mark.parametrize("text, party", [("pichli receipt cancel karo", None), ("last receipt undo", None), ("Rahul ki receipt cancel karo", "rahul")])
def test_parser_reads_reverse(text, party):
    actions = parse_receipt(normalize(text).text, text)
    assert actions and actions[0].type == "reverse_receipt" and actions[0].party == party


# ------------------------------------------------------------------------------------------- voice flow
def test_money_received_is_read_back_then_saved_on_yes(client):
    party = make_party(client, "Ramesh Gaikwad", opening=1700)
    bill = Bill(client, "SALES", language="en")
    reply = bill.say("Ramesh ne 500 diye")
    assert reply["status"] == "confirm"
    assert "500" in reply["speak"] and "1,200" in reply["speak"] and "cash" in reply["speak"]
    assert receipts_of(client, party["id"]) == []  # nothing saved before the yes
    reply = bill.say("haan")
    assert reply["receipt_changed"] is True and "RC/" in reply["speak"]
    assert owed(client, party["id"]) == 1200
    [receipt] = receipts_of(client, party["id"])
    assert (receipt["direction"], receipt["amount"], receipt["mode"], receipt["status"]) == ("RECEIVED", 500, "CASH", "ACTIVE")
    assert bill.invoice["items"] == []  # the bill itself is untouched


def test_payment_to_supplier_by_upi(client):
    party = make_party(client, "Ganpat Fertilizers", "SUPPLIER", opening=5000)
    bill = Bill(client, "PURCHASE", language="hi")
    reply = bill.say("Supplier Ganpat ko 2000 upi se diye")
    assert reply["status"] == "confirm" and "UPI" in reply["speak"] and "3,000" in reply["speak"]
    bill.say("haan")
    assert owed(client, party["id"]) == 3000
    [receipt] = receipts_of(client, party["id"])
    assert (receipt["direction"], receipt["mode"]) == ("PAID", "UPI")
    assert receipt["receipt_number"].startswith("PY/")


def test_no_means_nothing_saved(client):
    party = make_party(client, "Bhaskar Kale", opening=900)
    bill = Bill(client, "SALES", language="en")
    assert bill.say("Bhaskar se 100 mile")["status"] == "confirm"
    assert bill.say("1")["status"] == "confirm"  # not a yes / no: asked again, still nothing saved
    bill.say("nahi")
    assert receipts_of(client, party["id"]) == [] and owed(client, party["id"]) == 900
    assert bill.invoice["pending"] is None


def test_same_name_asks_which_one(client):
    make_party(client, "Suresh Pawar", opening=1000)
    shinde = make_party(client, "Suresh Shinde", opening=1000)
    bill = Bill(client, "SALES", language="en")
    reply = bill.say("Suresh ne 300 diye")
    assert reply["status"] == "clarify"
    assert [o["label"] for o in reply["invoice"]["pending"]["options"]] == ["Suresh Pawar", "Suresh Shinde"]
    reply = bill.say("2")
    assert reply["status"] == "confirm" and "Suresh Shinde" in reply["speak"]
    bill.say("yes")
    assert owed(client, shinde["id"]) == 700


def test_more_than_due_warns_and_keeps_advance(client):
    party = make_party(client, "Dinesh More", opening=200)
    bill = Bill(client, "SALES", language="en")
    reply = bill.say("Dinesh ne 500 diye")
    assert reply["status"] == "confirm"
    assert any(m["kind"] == "warning" and "300" in m["text"] for m in reply["messages"])
    bill.say("haan")
    assert owed(client, party["id"]) == -300
    assert "advance" in client.post(f"{API}/assistant/ask", json={"text": "Dinesh ka kitna baaki hai?"}).json()["answer"]


def test_undo_reverses_the_last_receipt_after_a_yes(client):
    party = make_party(client, "Vilas Jagtap", opening=1500)
    bill = Bill(client, "SALES", language="en")
    bill.say("Vilas ne 400 diye")
    bill.say("haan")
    assert owed(client, party["id"]) == 1100
    reply = bill.say("undo")
    assert reply["status"] == "confirm" and "400" in reply["speak"]
    assert owed(client, party["id"]) == 1100  # not yet
    bill.say("haan")
    assert owed(client, party["id"]) == 1500
    assert [r["status"] for r in receipts_of(client, party["id"])] == ["REVERSED"]
    assert bill.say("undo")["status"] == "error"  # nothing left to undo here


def test_reverse_by_name_and_bill_undo_still_works(client):
    party = make_party(client, "Kiran Bhosale", opening=800)
    bill = Bill(client, "SALES", language="en")
    bill.say("Kiran ne 300 diye")
    bill.say("haan")
    bill.say("2 bag urea")  # a bill change after the receipt: plain undo now undoes the bill line
    assert len(bill.invoice["items"]) == 1
    bill.say("undo")
    assert bill.invoice["items"] == [] and owed(client, party["id"]) == 500
    assert bill.say("Kiran ki receipt cancel karo")["status"] == "confirm"
    bill.say("haan")
    assert owed(client, party["id"]) == 800


def test_receipts_api_create_reverse_and_balances(client):
    party = make_party(client, "Ashok Salunkhe", opening=1000)
    res = client.post(f"{API}/receipts", json={"party_id": party["id"], "direction": "RECEIVED", "amount": 250, "mode": "BANK"})
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["outstanding"] == 750 and body["receipt"]["source"] == "form"
    balances = client.get(f"{API}/party-balances", params={"type": "CUSTOMER"}).json()
    assert next(b for b in balances if b["party_id"] == party["id"])["outstanding"] == 750
    rid = body["receipt"]["id"]
    assert client.post(f"{API}/receipts/{rid}/reverse").json()["status"] == "REVERSED"
    assert client.post(f"{API}/receipts/{rid}/reverse").status_code == 409
    assert owed(client, party["id"]) == 1000
    assert client.post(f"{API}/receipts", json={"party_id": party["id"], "direction": "RECEIVED", "amount": 0}).status_code == 422
