import os
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Throwaway database + rules-only parser, set BEFORE the app is imported.
_tmp = tempfile.mkdtemp(prefix="voice_invoice_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp, 'test.db').as_posix()}"
os.environ["API_KEY"] = ""
os.environ["AZURE_OPENAI_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


class Bill:
    """Tiny driver: talk to one draft invoice like the UI does."""

    def __init__(self, client: TestClient, bill_type: str = "SALES", language: str = "auto") -> None:
        self.client = client
        self.language = language
        self.id = client.post("/api/v1/invoices", json={"bill_type": bill_type, "language": language}).json()["id"]
        self.last: dict = {}

    def say(self, text: str, source: str = "voice") -> dict:
        res = self.client.post(f"/api/v1/invoices/{self.id}/voice", json={"text": text, "source": source, "language": self.language})
        assert res.status_code == 200, res.text
        self.last = res.json()
        return self.last

    @property
    def invoice(self) -> dict:
        return self.client.get(f"/api/v1/invoices/{self.id}").json()

    def line(self, name_part: str) -> dict:
        return next(i for i in self.invoice["items"] if name_part.lower() in i["product_name"].lower())

    def reply(self) -> str:
        return self.last["speak"]


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:  # runs lifespan: create tables + seed
        yield c


@pytest.fixture()
def sales(client):
    return Bill(client, "SALES")


@pytest.fixture()
def purchase(client):
    return Bill(client, "PURCHASE")


def stock_of(client: TestClient, name_part: str) -> float:
    rows = client.get("/api/v1/products", params={"search": name_part}).json()
    return rows[0]["stock_qty"]
