"""The voice flow from the product brief, end to end."""

import pytest

from tests.conftest import Bill, stock_of


def test_catalog_seeded(client):
    products = client.get("/api/v1/products").json()
    parties = client.get("/api/v1/parties").json()
    assert len(products) >= 15  # other test modules add masters to the shared DB
    assert len(parties) >= 10
    assert {p["party_type"] for p in parties} == {"CUSTOMER", "SUPPLIER"}


def test_full_sales_flow(client, sales):
    # 2. customer + bill type
    sales.say("Rahul ke liye sales bill banao")
    inv = sales.invoice
    assert inv["bill_type"] == "SALES" and inv["party_name"] == "Rahul Patil"

    # 3. "Nexa" is ambiguous (5kg / 10kg) -> asks, accepts "pehla"
    sales.say("Nexa don nag, 200 rupaye each, 18% GST")
    assert sales.last["status"] == "clarify"
    assert "Nexa 5kg" in sales.reply() and "Nexa 10kg" in sales.reply()
    assert sales.invoice["items"] == []  # nothing guessed
    sales.say("pehla")
    nexa = sales.line("Nexa 5kg")
    assert nexa["quantity"] == 2 and nexa["rate"] == 200 and nexa["gst_rate"] == 18
    assert nexa["line_total"] == pytest.approx(472.0)

    # 4. discount on urea (add it first)
    sales.say("Urea 3 bag")
    sales.say("Urea ka daha takke discount do")
    urea = sales.line("Urea")
    assert urea["discount_pct"] == 10 and sales.invoice["highlight_line_id"] == urea["id"]

    # 5. freight
    sales.say("Freight pachaas rupaye")
    assert sales.invoice["freight"] == 50

    # 6. edits by voice
    sales.say("Quantity 12 karo")  # applies to the last touched line (urea)
    assert sales.line("Urea")["quantity"] == 12
    sales.say("Nexa hata do")
    assert all("Nexa" not in i["product_name"] for i in sales.invoice["items"])
    sales.say("Discount hata do")
    assert sales.line("Urea")["discount_pct"] == 0

    # 7. totals: 12 * 270 = 3240, gst 5% = 162, freight 50 -> 3452
    inv = sales.invoice
    assert inv["subtotal"] == 3240 and inv["gst_total"] == 162 and inv["freight"] == 50
    assert inv["grand_total"] == 3452

    # 8. save needs an explicit yes
    stock_before = stock_of(client, "Urea")
    sales.say("Save")
    assert sales.last["status"] == "confirm"
    assert "Rahul Patil" in sales.reply() and "Should I save" in sales.reply()
    assert sales.invoice["status"] == "DRAFT" and sales.invoice["bill_number"] is None
    sales.say("haan")
    assert sales.last["status"] == "saved"
    inv = sales.invoice
    assert inv["status"] == "SAVED" and inv["bill_number"].startswith("SB/")
    assert stock_of(client, "Urea") == stock_before - 12


def test_confirm_declined_does_not_save(sales):
    sales.say("Amit ke liye sales bill banao")
    sales.say("DAP 2 bag")
    sales.say("Confirm")
    assert sales.last["status"] == "confirm"
    sales.say("nahi")
    assert sales.invoice["status"] == "DRAFT"
    # anything other than a clear yes must not save
    sales.say("Save")
    sales.say("maybe")
    assert sales.invoice["status"] == "DRAFT"


def test_yes_without_question_is_ignored(sales):
    sales.say("DAP 2 bag")
    sales.say("haan")
    assert sales.last["status"] == "unclear"
    assert sales.invoice["status"] == "DRAFT"


def test_purchase_flow_updates_stock(client, purchase):
    stock_before = stock_of(client, "Urea")
    purchase.say("Sharma Traders se 50 bag khad kharida, 900 rupaye per bag")
    assert purchase.last["status"] == "clarify"  # "khad" = which fertilizer?
    assert purchase.invoice["party_name"] == "Sharma Traders"
    purchase.say("1")  # first fertilizer option
    inv = purchase.invoice
    assert inv["bill_type"] == "PURCHASE" and len(inv["items"]) == 1
    line = inv["items"][0]
    assert line["quantity"] == 50 and line["rate"] == 900
    purchase.say("save")
    purchase.say("yes")
    assert purchase.invoice["bill_number"].startswith("PB/")
    assert stock_of(client, line["product_name"].split()[0]) >= 50
    assert stock_of(client, "Urea") in (stock_before, stock_before + 50)


def test_purchase_requires_supplier(purchase):
    purchase.say("Urea 5 bag")
    purchase.say("save")
    assert purchase.last["status"] == "error" and "supplier" in purchase.reply().lower()


def test_undo_last(sales):
    sales.say("Vanita ke liye sales bill banao")
    sales.say("DAP 2 bag")
    sales.say("Urea 4 bag")
    assert len(sales.invoice["items"]) == 2
    sales.say("Undo last")
    assert [i["product_name"] for i in sales.invoice["items"]] == ["DAP 50kg"]
    sales.say("undo")
    assert sales.invoice["items"] == []
    sales.say("undo")  # reverts the party selection too
    assert sales.invoice["party_name"] is None
    sales.say("undo")
    assert "nothing to undo" in sales.reply().lower() and sales.last["status"] == "error"


def test_unclear_speech_never_changes_bill(sales):
    sales.say("DAP 2 bag")
    before = sales.invoice
    for junk in ("", "   ", "hmm ok so", "asdf qwerty"):
        out = sales.say(junk)
        assert out["status"] in ("unclear", "error"), junk
    after = sales.invoice
    assert after["items"] == before["items"] and after["grand_total"] == before["grand_total"]
    assert "didn't catch" in sales.say("")["speak"]


def test_vanita_fuzzy_names(sales):
    for spoken in ("Wanita", "Banita", "Vanita"):
        bill = Bill(sales.client, "SALES")
        bill.say(f"{spoken} ke liye sales bill banao")
        assert bill.invoice["party_name"] == "Vanita Deshmukh", spoken


def test_marathi_and_hindi_replies(client):
    bill = Bill(client, "SALES", language="mr")
    out = bill.say("DAP 2 bag")
    assert "जोडले" in out["speak"] and out["lang"] == "mr"
    hi = Bill(client, "SALES", language="hi")
    out = hi.say("DAP 2 bag")
    assert "जोड़ दिए" in out["speak"]
    en = Bill(client, "SALES", language="en")
    assert en.say("DAP 2 bag")["speak"] == "Added 2 bags of DAP 50kg."


def test_devanagari_input(client):
    bill = Bill(client, "SALES", language="auto")
    bill.say("राहुल के लिए सेल्स बिल बनाओ")
    assert bill.invoice["party_name"] == "Rahul Patil"
    bill.say("डीएपी दोन नग")
    assert bill.line("DAP")["quantity"] == 2
    bill.say("युरिया पाच बैग")
    assert bill.line("Urea")["quantity"] == 5
    bill.say("फ्रेट पन्नास रुपये")
    assert bill.invoice["freight"] == 50


def test_numbers_in_hindi_marathi(sales):
    sales.say("DAP pachchis nag")
    assert sales.line("DAP")["quantity"] == 25
    sales.say("rate don she")
    assert sales.line("DAP")["rate"] == 200
    sales.say("Urea dedh bag")
    assert sales.line("Urea")["quantity"] == 1.5


def test_delete_needs_confirmation(client, sales):
    sales.say("DAP 1 bag")
    sales.say("bill delete karo")
    assert sales.last["status"] == "confirm" and sales.invoice["status"] == "DRAFT"
    sales.say("haan")
    assert sales.invoice["status"] == "CANCELLED"
    res = client.delete(f"/api/v1/invoices/{sales.id}")
    assert res.status_code in (400, 409)  # never without confirm=true


def test_multiple_actions_in_one_sentence(sales):
    sales.say("DAP 2 bag aur Urea 3 bag, freight 100 rupaye")
    inv = sales.invoice
    assert len(inv["items"]) == 2 and inv["freight"] == 100


def test_saved_bill_is_locked(client, sales):
    sales.say("DAP 1 bag")
    sales.say("save")
    sales.say("yes")
    res = client.post(f"/api/v1/invoices/{sales.id}/voice", json={"text": "Urea 1 bag"})
    assert res.status_code == 409


def test_insufficient_stock_blocks_save(client):
    bill = Bill(client, "SALES")
    bill.say("Sprayer 500 pump")
    assert "stock" in bill.reply().lower()  # warned while adding
    bill.say("save")
    bill.say("yes")
    assert bill.invoice["status"] == "DRAFT"


def test_typed_fallback_same_pipeline(sales):
    out = sales.say("DAP 2 bag", source="typed")
    assert out["status"] == "ok" and sales.line("DAP")["quantity"] == 2


def test_bill_numbers_are_sequential(client):
    numbers = []
    for _ in range(2):
        b = Bill(client, "SALES")
        b.say("Ganesh ke liye sales bill banao")
        b.say("Urea 1 bag")
        b.say("save")
        b.say("yes")
        numbers.append(b.invoice["bill_number"])
    first, second = (int(n.rsplit("/", 1)[1]) for n in numbers)
    assert second == first + 1
