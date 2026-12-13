def test_tts_without_deployment_is_503(client):
    from app.core.config import settings

    settings.azure_openai_tts_deployment = ""
    res = client.post("/api/v1/tts", json={"text": "Bill saved", "lang": "en"})
    assert res.status_code == 503  # the web app then falls back to the browser voice


def test_tts_returns_mp3(client, monkeypatch):
    from app.services import speech

    monkeypatch.setattr(speech, "synthesize", lambda text, lang: b"ID3fake")
    res = client.post("/api/v1/tts", json={"text": "Bill saved", "lang": "hi"})
    assert res.status_code == 200 and res.headers["content-type"] == "audio/mpeg" and res.content == b"ID3fake"


def test_voice_metrics(client):
    from tests.conftest import Bill

    bill = Bill(client)
    bill.say("Rahul ke liye sales bill banao")
    bill.say("Urea 2 bag 270 rupaye")
    bill.say("blah blah nothing")
    bill.say("save")
    bill.say("yes")
    m = client.get("/api/v1/dashboard/voice-metrics").json()
    assert m["commands"] >= 5
    assert 0 < m["understood_pct"] <= 100
    assert m["voice_pct"] > 0
    assert m["bills_timed"] >= 1 and m["median_seconds_per_bill"] is not None
