"""Speech in and out with Azure OpenAI: transcribe (voice -> text) and synthesize (text -> mp3).

Used by the web app (/transcribe, /tts) and the WhatsApp bot (voice notes in and out).
"""

from __future__ import annotations

from app.core.config import settings

# How the voice should sound. gpt-4o-mini-tts follows this; the older "tts" model ignores it.
_TONE = {
    "hi": "Speak in natural Hindi like a friendly shop assistant in India. Read numbers and rupee amounts clearly.",
    "mr": "Speak in natural Marathi like a friendly shop assistant in Maharashtra. Read numbers and rupee amounts clearly.",
    "en": "Speak in clear Indian English like a friendly, quick shop assistant. Read numbers and rupee amounts clearly.",
}


def _client():
    from openai import AzureOpenAI

    return AzureOpenAI(
        api_key=settings.azure_openai_api_key,
        azure_endpoint=settings.azure_openai_endpoint,
        api_version=settings.azure_openai_api_version,
        timeout=settings.azure_openai_timeout_seconds,
    )


def transcribe(audio: bytes, filename: str = "voice.ogg", mime: str = "audio/ogg") -> str:
    """Speech-to-text. Raises RuntimeError when no transcription deployment is configured."""
    if not (settings.azure_openai_configured and settings.azure_openai_transcribe_deployment):
        raise RuntimeError("voice notes need AZURE_OPENAI_TRANSCRIBE_DEPLOYMENT")
    res = _client().audio.transcriptions.create(
        model=settings.azure_openai_transcribe_deployment,
        file=(filename, audio, mime),
        prompt="Billing: customer, product, quantity, rate, GST, discount, freight. Hindi, Marathi or English.",
    )
    return (res.text or "").strip()


def synthesize(text: str, lang: str = "en") -> bytes:
    """Text-to-speech as mp3. Raises RuntimeError when no TTS deployment is configured."""
    if not settings.tts_configured:
        raise RuntimeError("spoken replies need AZURE_OPENAI_TTS_DEPLOYMENT")
    text = (text or "").strip()[:1500]
    if not text:
        raise ValueError("nothing to say")
    from openai import BadRequestError

    client = _client()
    args = dict(model=settings.azure_openai_tts_deployment, voice=settings.azure_openai_tts_voice, input=text, response_format="mp3")
    try:  # gpt-4o-mini-tts takes speaking instructions; the older tts / tts-hd models reject them
        return client.audio.speech.create(**args, instructions=_TONE.get(lang, _TONE["en"])).content
    except BadRequestError:
        return client.audio.speech.create(**args).content
