"""Form (manual) entry of sales / purchase lines: same rules as voice, and voice + forms can be mixed."""

from tests.conftest import Bill

API = "/api/v1"


def pid(client, name_part):
    return client.get(f"{API}/products", params={"search": name_part}).json()[0]["id"]


def test_manual_sales_line_edit_remove_and_mix_with_voice(client):
    bill = Bill(client, "SALES", "en")
    urea = pid(client, "Urea")
    res = client.post(f"{API}/invoices/{bill.id}/items", json={"product_id": urea, "quantity": 3, "discount": 10})
    assert res.status_code == 200, res.text
    inv = res.json()["invoice"]
    line = inv["items"][0]
    assert line["quantity"] == 3 and line["discount_pct"] == 10 and line["batch_no"]  # FEFO batch picked for us

    bill.say("dap 2 bag")  # voice on the same bill
    assert len(bill.invoice["items"]) == 2

    res = client.patch(f"{API}/invoices/{bill.id}/items/{line['id']}", json={"quantity": 5, "rate": 275})
    assert res.status_code == 200
    edited = next(i for i in res.json()["invoice"]["items"] if i["id"] == line["id"])
    assert edited["quantity"] == 5 and edited["rate"] == 275

    too_many = client.post(f"{API}/invoices/{bill.id}/items", json={"product_id": urea, "quantity": 100000})
    assert too_many.status_code == 200 and too_many.json()["status"] == "error"  # stock rule applies to forms too

    res = client.delete(f"{API}/invoices/{bill.id}/items/{line['id']}")
    assert [i["product_name"] for i in res.json()["invoice"]["items"]] == ["DAP 50kg"]

    # undo works on form edits as well
    undone = bill.say("undo last")
    assert any("Urea" in i["product_name"] for i in undone["invoice"]["items"])


def test_manual_purchase_with_batch_header_and_payment_then_save(client):
    bill = Bill(client, "PURCHASE", "en")
    sup = next(p for p in client.get(f"{API}/parties", params={"type": "SUPPLIER"}).json())
    assert client.patch(f"{API}/invoices/{bill.id}", json={"party_id": sup["id"]}).status_code == 200
    res = client.post(f"{API}/invoices/{bill.id}/items", json={
        "product_id": pid(client, "Mancozeb"), "quantity": 10, "rate": 350, "batch_no": "frm1", "expiry": "2028-03-31", "mrp": 420, "free_qty": 1,
    })
    item = res.json()["invoice"]["items"][0]
    assert item["batch_no"] == "FRM1" and item["exp_date"] == "2028-03-31" and item["free_qty"] == 1 and item["mrp"] == 420
    inv = client.patch(f"{API}/invoices/{bill.id}", json={"freight": 100, "supplier_bill_no": "S-77", "pay_mode": "CREDIT", "cash_paid": 1000, "bank_paid": 500, "bank_mode": "upi"}).json()
    assert inv["freight"] == 100 and inv["bank_mode"] == "UPI" and inv["cash_paid"] == 1000 and inv["bank_paid"] == 500
    assert abs(inv["cash_paid"] + inv["bank_paid"] + inv["credit_amount"] - inv["grand_total"]) < 0.01
    bill.say("save")
    bill.say("yes")
    assert bill.invoice["status"] == "SAVED", bill.reply()


def test_manual_rejects_unknown_product_and_finalised_bill(client):
    bill = Bill(client, "SALES", "en")
    assert client.post(f"{API}/invoices/{bill.id}/items", json={"product_id": 999999, "quantity": 1}).status_code == 422
    client.post(f"{API}/invoices/{bill.id}/items", json={"product_id": pid(client, "Urea"), "quantity": 1})
    bill.say("save")
    bill.say("yes")
    assert client.post(f"{API}/invoices/{bill.id}/items", json={"product_id": pid(client, "Urea"), "quantity": 1}).status_code == 409
