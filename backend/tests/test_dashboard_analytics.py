"""Dashboard chart data: agrees with the reports page, excludes drafts, validates the range."""

from datetime import date

from tests.conftest import Bill

URL = "/api/v1/dashboard/analytics"


def test_trend_matches_report_and_skips_drafts(client):
    today = date.today().isoformat()
    params = {"from": today, "to": today}
    before = client.get(URL, params=params).json()

    bill = Bill(client, "SALES", language="en")
    bill.say("Amit ke liye sales bill banao")
    bill.say("DAP 2 bag")
    bill.say("Save")
    bill.say("haan")
    inv = bill.invoice
    assert inv["status"] == "SAVED"
    Bill(client, "SALES", language="en").say("DAP 1 bag")  # draft: must not appear

    after = client.get(URL, params=params).json()
    report = client.get("/api/v1/reports/summary", params={"kind": "sales", **params}).json()
    sales = sum(r["sales"] for r in after["trend"])
    assert round(sales, 2) == round(report["net"], 2)
    assert round(sales - sum(r["sales"] for r in before["trend"]), 2) == round(inv["grand_total"], 2)
    assert set(after["payment_mix"]) == {"cash", "bank", "credit"}
    assert [a["label"] for a in after["aging"]] == ["0-30", "31-60", "61-90", "90+"]


def test_validation(client):
    assert client.get(URL, params={"from": "2025-02-01", "to": "2025-01-01"}).status_code == 422
    assert client.get(URL, params={"from": "2020-01-01", "to": "2025-01-01"}).status_code == 422
    assert client.get(URL, params={"granularity": "year"}).status_code == 422
    assert client.get(URL).status_code == 200
