"""Account groups + ledgers (SoulAgroNexus AccGroups / AccLedgers): REST rules and voice."""

import random
import string

from tests.conftest import Bill

API = "/api/v1"


def uid(prefix: str) -> str:
    return (prefix + "".join(random.choices(string.ascii_lowercase, k=6))).lower()


def test_fixed_groups_seeded_and_locked(client):
    groups = client.get(f"{API}/acc-groups").json()
    assert {g["id"] for g in groups} >= set(range(1, 29))
    assert next(g for g in groups if g["id"] == 25)["name"] == "Sundry Debtors"
    assert [g["id"] for g in client.get(f"{API}/acc-groups", params={"ledger_type": "B"}).json()] == [7, 8]
    assert [g["id"] for g in client.get(f"{API}/acc-groups", params={"ledger_type": "E"}).json()] == [5, 6]
    other = {g["id"] for g in client.get(f"{API}/acc-groups", params={"ledger_type": "O"}).json()}
    assert not other & {25, 26, 5, 6, 7, 8, 11}
    assert client.patch(f"{API}/acc-groups/5", json={"name": "Hacked"}).status_code == 400  # "Fixed Groups cannot be Update"
    assert client.delete(f"{API}/acc-groups/5").status_code == 409                          # "Fixed Groups cannot be deleted"


def test_group_rules_unique_loop_and_delete_guards(client):
    name = uid("grp")
    res = client.post(f"{API}/acc-groups", json={"name": name, "under_group_id": 6})
    assert res.status_code == 201, res.text
    group = res.json()
    assert group["id"] > 28 and group["under_group_name"] == "Indirect Expenses" and group["nature"] == "Expenses"
    assert client.post(f"{API}/acc-groups", json={"name": name.upper()}).status_code == 409
    child = client.post(f"{API}/acc-groups", json={"name": uid("kid"), "under_group_id": group["id"]}).json()
    # a group cannot move under its own child
    assert client.patch(f"{API}/acc-groups/{group['id']}", json={"under_group_id": child["id"]}).status_code == 409
    assert client.patch(f"{API}/acc-groups/{group['id']}", json={"nature": "Weird"}).status_code == 422
    assert client.patch(f"{API}/acc-groups/{group['id']}", json={"nature": "income", "affect_gross_profit": "Y"}).json()["nature"] == "Income"
    # child group blocks delete, then a ledger blocks delete
    assert client.delete(f"{API}/acc-groups/{group['id']}").status_code == 409
    ledger = client.post(f"{API}/acc-ledgers", json={"name": uid("led"), "group_id": child["id"]}).json()
    assert client.delete(f"{API}/acc-groups/{child['id']}").status_code == 409
    assert client.delete(f"{API}/acc-ledgers/{ledger['id']}").status_code == 204
    assert client.delete(f"{API}/acc-groups/{child['id']}").status_code == 204
    assert client.delete(f"{API}/acc-groups/{group['id']}").status_code == 204


def test_ledger_validation_fixed_and_defaults(client):
    assert client.delete(f"{API}/acc-ledgers/1").status_code == 400  # fixed ledgers (id <= 30)
    name = uid("bank")
    bad = client.post(f"{API}/acc-ledgers", json={"name": name, "group_id": 7, "account_no": "123", "ifsc_code": "SBIN0001234"})
    assert bad.status_code == 422 and "9" in bad.json()["detail"]
    assert client.post(f"{API}/acc-ledgers", json={"name": name, "group_id": 7, "account_no": "123456789012", "ifsc_code": "bad"}).status_code == 422
    ok = client.post(f"{API}/acc-ledgers", json={"name": name, "group_id": 7, "account_no": "123456789012", "ifsc_code": "sbin0001234",
                                                 "upi_id": "shop@okbank", "opening_balance": 5000, "is_default_bank": True})
    assert ok.status_code == 201, ok.text
    led = ok.json()
    assert led["id"] > 30 and led["ifsc_code"] == "SBIN0001234" and led["dr_cr_type"] == "CR" and led["group_name"] == "Bank Accounts"
    assert client.post(f"{API}/acc-ledgers", json={"name": name.upper(), "group_id": 7}).status_code == 409
    assert client.post(f"{API}/acc-ledgers", json={"name": uid("x"), "group_id": 11, "pan": "BAD"}).status_code == 422
    ex = client.post(f"{API}/acc-ledgers", json={"name": uid("rent"), "group_id": 6, "pan": "abcde1234f"}).json()
    assert ex["pan"] == "ABCDE1234F" and ex["dr_cr_type"] == "DR"
    assert [l["id"] for l in client.get(f"{API}/acc-ledgers", params={"ledger_type": "B"}).json()].count(led["id"]) == 1
    assert led["id"] not in [l["id"] for l in client.get(f"{API}/acc-ledgers", params={"ledger_type": "E"}).json()]
    assert client.patch(f"{API}/acc-ledgers/{led['id']}", json={"is_active": False}).json()["is_active"] is False
    assert client.delete(f"{API}/acc-ledgers/{led['id']}").status_code == 204


def test_voice_add_group_and_ledger_update_delete(client):
    g, l = uid("gv"), uid("lv")
    bill = Bill(client, "SALES", "en")
    out = bill.say(f"new account group {g} under indirect expenses nature expenses")
    assert out["status"] == "confirm", out["speak"]
    assert "Indirect Expenses" in out["speak"]
    assert bill.say("yes")["master_changed"] is True
    grp = next(x for x in client.get(f"{API}/acc-groups").json() if x["name"].lower() == g)
    assert grp["under_group_id"] == 6 and grp["nature"] == "Expenses"

    out = bill.say(f"new ledger {l} group {g} opening balance 2500 cr")
    assert out["status"] == "confirm", out["speak"]
    bill.say("yes")
    led = next(x for x in client.get(f"{API}/acc-ledgers").json() if x["name"].lower() == l)
    assert led["group_id"] == grp["id"] and led["opening_balance"] == 2500 and led["dr_cr_type"] == "CR"

    out = bill.say(f"update ledger {l} pan abcde1234f")
    assert out["status"] == "confirm"
    bill.say("yes")
    assert next(x for x in client.get(f"{API}/acc-ledgers").json() if x["id"] == led["id"])["pan"] == "ABCDE1234F"

    # a bad value is refused before asking yes
    out = bill.say(f"update ledger {l} pan nonsense")
    assert out["status"] != "confirm" and any(m["kind"] == "error" for m in out["messages"])

    # group with a ledger cannot be deleted; fixed ones neither
    bill.say(f"delete group {g}")
    out = bill.say("yes")
    assert any(m["kind"] == "error" for m in out["messages"])
    bill.say(f"delete ledger {l}")
    bill.say("yes")
    bill.say(f"delete group {g}")
    bill.say("yes")
    assert not [x for x in client.get(f"{API}/acc-groups").json() if x["name"].lower() == g]
    bill.say("delete group direct expenses")
    out = bill.say("yes")
    assert any(m["kind"] == "error" for m in out["messages"])
