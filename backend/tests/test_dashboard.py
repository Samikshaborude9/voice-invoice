from app.core.database import SessionLocal
from app.services import insights


def test_summary_shape(client):
    data = client.get("/api/v1/dashboard/summary").json()
    assert {"revenue", "purchases", "net", "new_customers", "checklist", "top_debtors"} <= data.keys()
    assert [c["key"] for c in data["checklist"]][:2] == ["business", "customer"]


def test_firm_patch(client):
    res = client.patch("/api/v1/firm", json={"address": "12 MG Road, Pune", "phone": "9876543210"})
    assert res.status_code == 200 and res.json()["address"] == "12 MG Road, Pune"
    keys = {c["key"]: c["done"] for c in client.get("/api/v1/dashboard/summary").json()["checklist"]}
    assert keys["business"] is True


def test_questions(client):
    assert client.post("/api/v1/assistant/ask", json={"text": "Rahul ke liye sales bill banao"}).json()["matched"] is False
    today = client.post("/api/v1/assistant/ask", json={"text": "aaj ki sales kitni hai?"}).json()
    assert today["matched"] and "Sales today" in today["answer"]
    owed = client.post("/api/v1/assistant/ask", json={"text": "Who owes us the most money?"}).json()
    assert owed["matched"]
    with SessionLocal() as db:
        assert insights.answer(db, "hello there") is None
