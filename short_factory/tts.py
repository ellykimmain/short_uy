"""Gemini TTS narration.

Gemini 3.x TTS treats the input text as a verbatim transcript, so delivery
direction has to travel in ``speech_metadata.style`` - if you write
"Speak calmly: ..." in the text, the model may simply read that instruction out
loud. These models also need the ``v1beta`` API surface and return WAV by
default (older preview models returned headerless PCM), so both containers are
accepted here.
"""

from __future__ import annotations

import base64
import io
import re
import wave
from pathlib import Path


def _write_pcm_wav(path: Path, pcm: bytes, rate: int = 24000, channels: int = 1) -> Path:
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(pcm)
    return path


def _pcm_rate_from_mime(mime: str | None) -> int:
    if not mime:
        return 24000
    match = re.search(r"rate=(\d+)", mime)
    return int(match.group(1)) if match else 24000


def generate_tts(
    provider,
    text: str,
    output: Path,
    voice: str = "Kore",
    language: str = "en-US",
    style: str | None = None,
    model: str | None = None,
) -> bool:
    """Render narration to ``output`` as a WAV. Returns False when unavailable."""
    text = (text or "").strip()
    if not text:
        return False
    client = getattr(provider, "tts_client", None)
    client = client() if callable(client) else None
    if client is None:
        return False

    try:
        from google.genai import types
    except Exception:
        return False

    contents = text
    if style:
        try:
            contents = types.Content(
                role="user",
                parts=[types.Part(text=text, speech_metadata=types.SpeechMetadata(style=style))],
            )
        except Exception:
            contents = text

    try:
        response = client.models.generate_content(
            model=model or provider.config.tts_model,
            contents=contents,
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice)
                    ),
                    language_code=language,
                ),
            ),
        )
    except Exception:
        return False

    part = None
    try:
        part = response.candidates[0].content.parts[0]
    except (AttributeError, IndexError, TypeError):
        for candidate in getattr(response, "parts", None) or []:
            if getattr(candidate, "inline_data", None) is not None:
                part = candidate
                break
    inline = getattr(part, "inline_data", None)
    if inline is None or getattr(inline, "data", None) is None:
        return False

    data = inline.data
    if isinstance(data, str):
        data = base64.b64decode(data)
    mime = getattr(inline, "mime_type", None) or ""
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)

    if data[:4] == b"RIFF":
        output.write_bytes(data)
        return True
    rate = _pcm_rate_from_mime(mime)
    _write_pcm_wav(output, data, rate=rate)
    return True


def wav_seconds(path: Path) -> float:
    try:
        with wave.open(str(path), "rb") as wf:
            rate = wf.getframerate() or 1
            return wf.getnframes() / float(rate)
    except Exception:
        try:
            with open(path, "rb") as handle:
                header = io.BytesIO(handle.read(64))
            with wave.open(header, "rb") as wf:
                return wf.getnframes() / float(wf.getframerate() or 1)
        except Exception:
            return 0.0
