"""Reports page backend: saved bills in a date range, net of returns."""

from datetime import date

from tests.conftest import Bill


def test_sales_report_counts_saved_bills_only(client):
    today = date.today().isoformat()
    before = client.get("/api/v1/reports/summary", params={"kind": "sales", "from": today, "to": today}).json()

    saved = Bill(client, "SALES", language="en")
    saved.say("Amit ke liye sales bill banao")
    saved.say("DAP 2 bag")
    saved.say("Save")
    saved.say("haan")
    inv = saved.invoice
    assert inv["status"] == "SAVED"
    Bill(client, "SALES", language="en").say("DAP 1 bag")  # left as a draft: not in the report

    after = client.get("/api/v1/reports/summary", params={"kind": "sales", "from": today, "to": today}).json()
    assert after["bill_count"] == before["bill_count"] + 1
    assert round(after["net"] - before["net"], 2) == round(inv["grand_total"], 2)
    row = next(b for b in after["bills"] if b["id"] == inv["id"])
    assert row["bill_number"] == inv["bill_number"] and row["item_count"] == len(inv["items"])
    assert after["days"][-1]["date"] == today

    purchases = client.get("/api/v1/reports/summary", params={"kind": "purchase", "from": today, "to": today}).json()
    assert all(b["bill_type"].startswith("PURCHASE") for b in purchases["bills"])


def test_report_defaults_and_validation(client):
    out = client.get("/api/v1/reports/summary").json()
    assert out["kind"] == "sales" and out["from"] == date.today().replace(day=1).isoformat()
    bad = client.get("/api/v1/reports/summary", params={"from": "2026-05-02", "to": "2026-05-01"})
    assert bad.status_code == 422
    assert client.get("/api/v1/reports/summary", params={"kind": "stock"}).status_code == 422
