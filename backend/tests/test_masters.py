"""Masters (SoulAgroNexus rules): REST CRUD + guards, voice add / update / delete, opening stock, stock locations."""

import random
import string

import pytest

from tests.conftest import Bill

API = "/api/v1"


def uid(prefix: str) -> str:
    return (prefix + "".join(random.choices(string.ascii_lowercase, k=6))).lower()


def say_yes(bill: Bill):
    return bill.say("yes")


# ------------------------------------------------------------------ stock locations
def test_default_location_exists_and_bills_use_it(client):
    locations = client.get(f"{API}/stock-locations").json()
    assert locations and any(l["default_sales"] for l in locations) and any(l["default_purchase"] for l in locations)
    bill = Bill(client, "SALES")
    assert bill.invoice["location_id"] is not None and bill.invoice["location_name"]


def test_location_rules_max_five_unique_default_and_delete_guards(client):
    base = client.get(f"{API}/stock-locations").json()
    made = []
    for i in range(5 - len(base)):
        res = client.post(f"{API}/stock-locations", json={"name": uid("Godown")})
        assert res.status_code == 201, res.text
        made.append(res.json())
    over = client.post(f"{API}/stock-locations", json={"name": uid("Extra")})
    assert over.status_code == 400 and "Maximum 5" in over.json()["detail"]

    dup = client.post(f"{API}/stock-locations", json={"name": made[0]["name"].lower()}) if made else None
    if dup is not None:
        assert dup.status_code in (400, 409)

    # only one default per side: make a new location the sales default, the old one loses it
    target = made[-1] if made else base[-1]
    res = client.patch(f"{API}/stock-locations/{target['id']}", json={"name": target["name"], "default_sales": True})
    assert res.status_code == 200 and res.json()["default_sales"]
    assert sum(1 for l in client.get(f"{API}/stock-locations").json() if l["default_sales"]) == 1

    # a location with stock cannot be deleted; an empty one can
    stocked = next(l for l in client.get(f"{API}/stock-locations").json() if l["stock_qty"] > 0)
    assert client.delete(f"{API}/stock-locations/{stocked['id']}").status_code == 409
    for loc in made:
        if loc["id"] != target["id"]:
            assert client.delete(f"{API}/stock-locations/{loc['id']}").status_code == 204
    if target in made:
        assert client.delete(f"{API}/stock-locations/{target['id']}").status_code == 204
    assert any(l["default_sales"] for l in client.get(f"{API}/stock-locations").json())  # a default is always kept


# ------------------------------------------------------------------ category / unit
def test_category_and_unit_guards(client):
    name = uid("Cat")
    cat = client.post(f"{API}/categories", json={"name": name}).json()
    assert client.post(f"{API}/categories", json={"name": name.lower()}).status_code == 409
    unit = client.post(f"{API}/units", json={"name": uid("u").lower()}).json()
    prod = client.post(f"{API}/products", json={"name": uid("Item"), "category": cat["name"], "unit": unit["name"]})
    assert prod.status_code == 201
    assert client.delete(f"{API}/categories/{cat['id']}").status_code == 409  # assigned to a product
    assert client.delete(f"{API}/units/{unit['id']}").status_code == 409
    assert client.delete(f"{API}/products/{prod.json()['id']}").status_code == 204
    assert client.delete(f"{API}/categories/{cat['id']}").status_code == 204
    assert client.delete(f"{API}/units/{unit['id']}").status_code == 204


# ------------------------------------------------------------------ parties
def test_party_validation_and_guards(client):
    name = uid("Party")
    bad = client.post(f"{API}/parties", json={"name": name, "party_type": "CUSTOMER", "phone": "123"})
    assert bad.status_code == 422 or bad.status_code == 409
    bad = client.post(f"{API}/parties", json={"name": name, "party_type": "CUSTOMER", "gstin": "NOTAGSTIN"})
    assert bad.status_code == 422
    ok = client.post(f"{API}/parties", json={"name": name, "party_type": "CUSTOMER", "phone": "+91 98765 43210", "gstin": "27abcde1234f1z5"})
    assert ok.status_code == 201, ok.text
    party = ok.json()
    assert party["phone"] == "9876543210" and party["gstin"] == "27ABCDE1234F1Z5" and party["gst_state_code"] == "27"
    assert client.post(f"{API}/parties", json={"name": name, "party_type": "CUSTOMER"}).status_code == 409
    assert client.post(f"{API}/parties", json={"name": name, "party_type": "SUPPLIER"}).status_code == 201  # same name, other type

    # a saved bill locks the type and blocks delete (SoulAgroNexus: "Sales bill exists, unable to delete party")
    sale = Bill(client, "SALES", "en")
    sale.say(f"{name} ke liye sales bill banao")
    sale.say("urea 1 bag")
    sale.say("save")
    sale.say("yes")
    assert sale.invoice["status"] == "SAVED", sale.reply()
    assert client.patch(f"{API}/parties/{party['id']}", json={"party_type": "SUPPLIER"}).status_code in (409,)
    assert client.delete(f"{API}/parties/{party['id']}").status_code == 409
    assert client.patch(f"{API}/parties/{party['id']}", json={"is_active": False}).json()["is_active"] is False


# ------------------------------------------------------------------ products
def test_product_crud_with_opening_stock_and_delete_guard(client):
    name = uid("Prod")
    res = client.post(f"{API}/products", json={"name": name, "category": "Fertilizer", "unit": "bag", "gst_rate": 5,
                                                 "sale_price": 100, "purchase_price": 80, "opening_qty": 25})
    assert res.status_code == 201, res.text
    product = res.json()
    assert product["stock_qty"] == 25 and product["sku"]
    assert client.post(f"{API}/products", json={"name": name.lower(), "category": "Fertilizer"}).status_code == 409
    rows = client.get(f"{API}/stock", params={"product_id": product["id"]}).json()
    assert len(rows) == 1 and rows[0]["on_hand"] == 25
    assert client.delete(f"{API}/products/{product['id']}").status_code == 409  # stock left
    batch_id = rows[0]["batch_id"]
    assert client.post(f"{API}/stock/adjust", json={"batch_id": batch_id, "qty_change": -26}).status_code == 409  # below zero
    assert client.post(f"{API}/stock/adjust", json={"batch_id": batch_id, "qty_change": -25}).status_code == 201
    assert client.patch(f"{API}/products/{product['id']}", json={"sale_price": 120}).json()["sale_price"] == 120
    assert client.delete(f"{API}/products/{product['id']}").status_code == 204


# ------------------------------------------------------------------ voice: add / update / delete
def test_voice_add_customer_needs_yes(client):
    name = uid("Zed")
    bill = Bill(client, "SALES", "en")
    out = bill.say(f"new customer {name} phone 9876543210 city Pune credit limit 20000")
    assert out["status"] == "confirm" and name.capitalize() in out["speak"]
    assert not [p for p in client.get(f"{API}/parties").json() if p["name"].lower() == name]  # nothing saved yet
    out = say_yes(bill)
    assert out["master_changed"] is True
    party = next(p for p in client.get(f"{API}/parties").json() if p["name"].lower() == name)
    assert party["phone"] == "9876543210" and party["city"] == "Pune" and party["credit_limit"] == 20000
    assert party["party_type"] == "CUSTOMER"


def test_voice_decline_changes_nothing(client):
    name = uid("Nope")
    bill = Bill(client, "SALES", "en")
    bill.say(f"add supplier {name} traders")
    out = bill.say("no")
    assert out["master_changed"] is False
    assert not [p for p in client.get(f"{API}/parties").json() if name in p["name"].lower()]


def test_voice_add_product_creates_category_unit_and_stock(client):
    name = uid("Zinc")
    cat = uid("Cat").lower()
    bill = Bill(client, "PURCHASE", "en")
    out = bill.say(f"new product {name} category {cat} unit carton gst 12 percent sale price 500 purchase price 400 opening stock 30")
    assert out["status"] == "confirm", out["speak"]
    say_yes(bill)
    product = next(p for p in client.get(f"{API}/products").json() if p["name"].lower() == name)
    assert product["category"].lower() == cat and product["unit"] == "carton" and product["gst_rate"] == 12
    assert product["sale_price"] == 500 and product["purchase_price"] == 400 and product["stock_qty"] == 30
    assert any(c["name"].lower() == cat for c in client.get(f"{API}/categories").json())
    # the new product is immediately billable by voice
    sale = Bill(client, "SALES", "en")
    sale.say(f"{name} 2 carton")
    assert sale.line(name)["quantity"] == 2


def test_voice_update_and_delete_guard(client):
    name = uid("Upd")
    client.post(f"{API}/parties", json={"name": name.capitalize(), "party_type": "CUSTOMER"})
    bill = Bill(client, "SALES", "en")
    out = bill.say(f"update customer {name} phone 9999988888 city Nashik")
    assert out["status"] == "confirm"
    say_yes(bill)
    party = next(p for p in client.get(f"{API}/parties").json() if p["name"].lower() == name)
    assert party["phone"] == "9999988888" and party["city"] == "Nashik"
    bill.say(f"delete customer {name}")
    say_yes(bill)
    assert not [p for p in client.get(f"{API}/parties").json() if p["name"].lower() == name]


def test_voice_delete_product_with_bills_is_refused(client):
    bill = Bill(client, "SALES", "en")
    sale = Bill(client, "SALES", "en")
    sale.say("urea 1 bag")
    sale.say("save")
    sale.say("yes")
    out = bill.say("delete product urea 45kg")
    assert out["status"] == "confirm"
    out = say_yes(bill)
    assert any(m["kind"] == "error" for m in out["messages"])
    assert any(p["name"] == "Urea 45kg" for p in client.get(f"{API}/products").json())


def test_voice_opening_stock_and_location_stock_is_separate(client):
    loc_name = uid("Shed")
    loc = client.post(f"{API}/stock-locations", json={"name": loc_name}).json() if len(client.get(f"{API}/stock-locations").json()) < 5 else None
    if loc is None:
        pytest.skip("location limit already reached by another test")
    bill = Bill(client, "SALES", "en")
    out = bill.say(f"opening stock sprayer pump 5 pcs batch SP1 location {loc_name}")
    assert out["status"] == "confirm", out["speak"]
    say_yes(bill)
    rows = client.get(f"{API}/stock", params={"location_id": loc["id"]}).json()
    assert [(r["product_name"], r["batch_no"], r["on_hand"]) for r in rows] == [("Sprayer Pump 16L", "SP1", 5)]

    # a sales bill at the default location cannot sell from this shed, and the shed can be selected by voice
    sale = Bill(client, "SALES", "en")
    sale.say(f"location {loc_name}")
    assert sale.invoice["location_id"] == loc["id"]
    sale.say("sprayer pump 3")
    assert [(i["batch_no"], i["quantity"]) for i in sale.invoice["items"]] == [("SP1", 3)]
    sale.say("save")
    sale.say("yes")
    assert sale.invoice["status"] == "SAVED", sale.reply()
    left = client.get(f"{API}/stock", params={"location_id": loc["id"]}).json()
    assert left[0]["on_hand"] == 2
    assert client.delete(f"{API}/stock-locations/{loc['id']}").status_code == 409  # stock + bills reference it


def test_billing_commands_are_not_mistaken_for_masters(client):
    sale = Bill(client, "SALES", "en")
    out = sale.say("customer rahul")
    assert out["status"] != "confirm"
    out = sale.say("add urea 2 bag")
    assert out["status"] != "confirm" and sale.line("urea")["quantity"] == 2
