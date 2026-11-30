"""SoulAgroNexus-style sales & purchase: batches, tax types, GST split, payments, returns."""

import pytest

from tests.conftest import Bill, stock_of


def product(client, name_part):
    return client.get("/api/v1/products", params={"search": name_part}).json()[0]


def batches(client, name_part):
    return client.get(f"/api/v1/products/{product(client, name_part)['id']}/batches").json()


def buy(client, text_lines, party="Sharma Traders"):
    bill = Bill(client, "PURCHASE", language="en")
    bill.say(f"{party} se " + text_lines)
    bill.say("save")
    bill.say("yes")
    assert bill.invoice["status"] == "SAVED", bill.reply()
    return bill


# ------------------------------------------------------------------ purchase creates batches, sales use FEFO
def test_purchase_creates_batch_and_sale_splits_fefo(client):
    before = stock_of(client, "Mancozeb")
    buy(client, "10 packet mancozeb kharida, 355 rupaye each, batch M1, expiry 06/2027, mrp 450")
    by_no = {b["batch_no"]: b for b in batches(client, "Mancozeb")}
    assert by_no["M1"]["on_hand"] == 10 and by_no["M1"]["exp_date"] == "2027-06-30" and by_no["M1"]["mrp"] == 450
    assert stock_of(client, "Mancozeb") == before + 10

    sale = Bill(client, "SALES", language="en")
    sale.say("Rahul ke liye sales bill banao")
    sale.say("mancozeb 15 packet")  # earliest expiry (M1, 10) first, then the opening batch (5)
    lines = sale.invoice["items"]
    assert [(i["batch_no"], i["quantity"]) for i in lines] == [("M1", 10), ("OPEN-PST-MAN-1", 5)]
    sale.say("save")
    sale.say("yes")
    assert sale.invoice["status"] == "SAVED"
    left = {b["batch_no"]: b["on_hand"] for b in batches(client, "Mancozeb")}
    assert left["M1"] == 0 and left["OPEN-PST-MAN-1"] == 43


def test_same_batch_with_different_rate_is_refused(client):
    buy(client, "5 packet glyphosate kharida, 400 rupaye each, batch G1, expiry 2028-03-31")
    bill = Bill(client, "PURCHASE", language="en")
    bill.say("Sharma Traders se 5 packet glyphosate kharida, 450 rupaye each, batch G1, expiry 2028-03-31")
    bill.say("save")
    assert bill.last["status"] == "error" and "already exists" in bill.reply()


def test_sale_changes_batch_by_voice(client):
    buy(client, "6 packet neem oil kharida, 470 rupaye each, batch N7, expiry 05/2027")
    sale = Bill(client, "SALES", language="en")
    sale.say("neem oil 2 bottle")
    assert sale.invoice["items"][0]["batch_no"] == "N7"  # earliest expiry
    sale.say("batch change")
    assert sale.last["status"] == "clarify" and "OPEN-PST-NEEM-1" in sale.reply()
    sale.say("2")
    assert sale.invoice["items"][0]["batch_no"] == "OPEN-PST-NEEM-1"


def test_expired_batch_is_never_sold(client):
    buy(client, "5 bottle chlorpyrifos kharida, 300 rupaye each, batch COLD1, expiry 01/2020")
    sale = Bill(client, "SALES", language="en")
    sale.say("chlorpyrifos 2 bottle")
    assert sale.invoice["items"][0]["batch_no"] != "COLD1"
    expired = [b for b in batches(client, "Chlorpyrifos") if b["batch_no"] == "COLD1"][0]
    assert expired["expired"] is True


# ------------------------------------------------------------------ tax type + GST split
def test_gst_split_cgst_sgst_vs_igst(client):
    same_state = Bill(client, "SALES", language="en")
    same_state.say("Rahul ke liye sales bill banao")
    same_state.say("DAP 2 bag")
    inv = same_state.invoice
    assert (inv["cgst_total"], inv["sgst_total"], inv["igst_total"]) == (67.5, 67.5, 0)

    other_state = Bill(client, "SALES", language="en")
    other_state.say("Amit ke liye sales bill banao")  # Indore => state 23 != firm 27
    other_state.say("DAP 2 bag")
    inv = other_state.invoice
    assert (inv["cgst_total"], inv["sgst_total"], inv["igst_total"]) == (0, 0, 135)
    assert inv["items"][0]["igst_amt"] == 135


def test_tax_types_exclusive_inclusive_none(sales):
    sales.say("DAP 2 bag")  # 2 x 1350 @5%
    assert (sales.invoice["taxable_total"], sales.invoice["gst_total"], sales.invoice["grand_total"]) == (2700, 135, 2835)
    sales.say("tax inclusive")
    inv = sales.invoice
    assert inv["tax_type"] == "I" and inv["grand_total"] == 2700 and inv["taxable_total"] == pytest.approx(2571.43)
    assert inv["gst_total"] == pytest.approx(128.57)
    sales.say("no tax")
    inv = sales.invoice
    assert inv["tax_type"] == "N" and inv["gst_total"] == 0 and inv["grand_total"] == 2700
    sales.say("undo")
    assert sales.invoice["tax_type"] == "I"


# ------------------------------------------------------------------ totals: postage, bill discount, round off
def test_charges_bill_discount_and_round_off(sales):
    sales.say("DAP 1 bag")  # 1350 + 5% = 1417.50
    sales.say("postage 20 rupaye")
    sales.say("bill discount 100 rupaye")
    inv = sales.invoice
    assert inv["postage"] == 20 and inv["gross_bill_discount"] == 100
    assert inv["grand_total"] == 1338 and inv["round_off"] == 0.5  # 1417.50 + 20 - 100 = 1337.50 -> 1338
    sales.say("round off 0")
    assert sales.invoice["grand_total"] == 1337.5
    sales.say("narration deliver by evening")
    assert sales.invoice["narration"] == "deliver by evening"


# ------------------------------------------------------------------ free qty moves stock but is not billed
def test_free_quantity(client):
    before = stock_of(client, "Imidacloprid")
    bill = Bill(client, "SALES", language="en")
    bill.say("imidacloprid 2 bottle free 1")
    line = bill.invoice["items"][0]
    assert line["quantity"] == 2 and line["free_qty"] == 1 and line["gross_total" if False else "taxable_amt"] == 620
    bill.say("save")
    bill.say("yes")
    assert stock_of(client, "Imidacloprid") == before - 3


# ------------------------------------------------------------------ payment + credit limit
def test_credit_limit_and_partial_payment(client):
    bill = Bill(client, "SALES", language="en")
    bill.say("Vanita ke liye sales bill banao")  # credit limit 10,000
    bill.say("sprayer 5 pump")  # 5 x 2400 + 18% = 14,160
    bill.say("udhaar")
    assert bill.invoice["pay_mode"] == "CREDIT" and bill.invoice["credit_amount"] == 14160
    bill.say("save")
    assert bill.last["status"] == "error" and "credit limit" in bill.reply()
    assert bill.invoice["pending"] is None

    bill.say("cash 5000 baki udhaar")
    inv = bill.invoice
    assert (inv["cash_paid"], inv["credit_amount"]) == (5000, 9160)
    bill.say("save")
    assert "credit ₹9,160" in bill.reply()
    bill.say("yes")
    assert bill.invoice["status"] == "SAVED"
    vanita = [p for p in client.get("/api/v1/parties").json() if p["name"] == "Vanita Deshmukh"][0]
    out = client.get(f"/api/v1/parties/{vanita['id']}/outstanding").json()
    assert out["outstanding"] == 9160 and out["credit_limit"] == 10000


def test_credit_needs_a_party(sales):
    sales.say("DAP 1 bag")
    sales.say("udhaar")
    sales.say("save")
    assert sales.last["status"] == "error" and "customer or supplier" in sales.reply()


# ------------------------------------------------------------------ returns
def test_sales_return_restores_the_original_batch(client):
    sale = Bill(client, "SALES", language="en")
    sale.say("Ganesh ke liye sales bill banao")
    sale.say("neem oil 4 bottle")
    batch_no = sale.invoice["items"][0]["batch_no"]
    sale.say("save")
    sale.say("yes")
    number = sale.invoice["bill_number"]
    before = {b["batch_no"]: b["on_hand"] for b in batches(client, "Neem Oil")}

    ret = Bill(client, "SALES", language="en")
    ret.say(f"{number} return karo")
    inv = ret.invoice
    assert inv["bill_type"] == "SALES_RETURN" and inv["party_name"] == "Ganesh Jadhav" and inv["items"][0]["quantity"] == 4
    ret.say("quantity 5 karo")
    assert "Only 4" in ret.reply() and ret.invoice["items"][0]["quantity"] == 4
    ret.say("quantity 1 karo")
    ret.say("save")
    ret.say("yes")
    assert ret.invoice["bill_number"].startswith("SR/")
    after = {b["batch_no"]: b["on_hand"] for b in batches(client, "Neem Oil")}
    assert after[batch_no] == before[batch_no] + 1

    original = client.get(f"/api/v1/invoices/{sale.id}").json()
    assert original["items"][0]["returned_qty"] == 1

    again = Bill(client, "SALES", language="en")
    again.say(f"{number} return karo")
    assert again.invoice["items"][0]["quantity"] == 3  # only what is left to return
    out = client.get(f"/api/v1/parties/{[p for p in client.get('/api/v1/parties').json() if p['name']=='Ganesh Jadhav'][0]['id']}/outstanding").json()
    assert out["outstanding"] <= 0 or out["outstanding"] == 0  # cash sale + credit note => nothing owed


def test_purchase_return_blocked_when_batch_was_sold(client):
    buy(client, "5 packet zinc kharida, 590 rupaye each, batch Z1, expiry 2099-12-31")
    bill_no = None
    purchases = client.get("/api/v1/invoices", params={"status": "SAVED"}).json()
    bill_no = next(p for p in purchases if p["bill_type"] == "PURCHASE")["bill_number"]

    sale = Bill(client, "SALES", language="en")
    sale.say("zinc 2 packet")
    sale.say("batch z1")  # move the line to the purchased batch
    assert sale.invoice["items"][0]["batch_no"] == "Z1"
    sale.say("save")
    sale.say("yes")

    ret = Bill(client, "PURCHASE", language="en")
    ret.say(f"{bill_no} return karo")
    assert ret.invoice["bill_type"] == "PURCHASE_RETURN"
    ret.say("save")
    assert ret.last["status"] == "error" and "only 3 left" in ret.reply()
    ret.say("quantity 3 karo")
    ret.say("save")
    ret.say("yes")
    assert ret.invoice["status"] == "SAVED" and ret.invoice["bill_number"].startswith("PR/")


def test_return_rejects_new_items(client):
    sale = Bill(client, "SALES", language="en")
    sale.say("DAP 1 bag")
    sale.say("save")
    sale.say("yes")
    ret = Bill(client, "SALES", language="en")
    ret.say(f"{sale.invoice['bill_number']} return karo")
    ret.say("urea 2 bag")
    assert "cannot be added to a return" in ret.reply()
    res = client.post("/api/v1/invoices/return", json={"source_invoice_id": sale.id})
    assert res.status_code == 201 and res.json()["bill_type"] == "SALES_RETURN"


def test_payment_split_with_comma(sales):
    sales.say("sprayer 1 pump")  # 2400 + 18% = 2832
    sales.say("Cash 1000, baki udhaar")
    inv = sales.invoice
    assert (inv["pay_mode"], inv["cash_paid"], inv["credit_amount"]) == ("CREDIT", 1000, 1832)
    sales.say("bank upi 500")
    inv = sales.invoice
    assert (inv["cash_paid"], inv["bank_paid"], inv["bank_mode"], inv["credit_amount"]) == (1000, 500, "UPI", 1332)
