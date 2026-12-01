"""Gemini provider: creative briefs (JSON) and cinematic stills.

Everything degrades gracefully: with no API key, or when a model call fails, the
caller gets an empty dict / ``False`` and the factory falls back to its local
script and procedural visual. That way a render is never blocked by a provider.
"""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path

from .config import Config


def _strip_code_fence(text: str) -> str:
    text = text.strip()
    fence = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.S)
    if fence:
        return fence.group(1).strip()
    return text


class GeminiProvider:
    def __init__(self, config: Config):
        self.config = config
        self.client = None
        self._tts_client = None
        if config.gemini_api_key:
            try:
                from google import genai

                self.client = genai.Client(api_key=config.gemini_api_key)
            except Exception:
                self.client = None

    # ---------------------------------------------------------------- text
    @property
    def available(self) -> bool:
        return self.client is not None

    def generate_content(self, prompt: str) -> dict:
        """Return a JSON object from the text model, or ``{}`` on any failure."""
        if not self.client:
            return {}
        try:
            from google.genai import types

            response = self.client.models.generate_content(
                model=self.config.text_model,
                contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json"),
            )
            text = getattr(response, "text", "") or ""
            if not text.strip():
                return {}
            payload = _strip_code_fence(text)
            try:
                data = json.loads(payload)
            except json.JSONDecodeError:
                match = re.search(r"\{.*\}", payload, re.S)
                if not match:
                    return {}
                data = json.loads(match.group(0))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    # --------------------------------------------------------------- image
    def generate_image(
        self,
        prompt: str,
        output_path: Path,
        aspect_ratio: str = "9:16",
        image_size: str | None = None,
    ) -> bool:
        """Generate a still. Returns False when unavailable or on provider error."""
        if not self.client:
            return False
        try:
            from google.genai import types

            response = self.client.models.generate_content(
                model=self.config.image_model,
                contents=[prompt],
                config=types.GenerateContentConfig(
                    response_modalities=["IMAGE"],
                    image_config=types.ImageConfig(
                        aspect_ratio=aspect_ratio,
                        image_size=image_size or self.config.image_size,
                    ),
                ),
            )
        except Exception:
            return False

        for part in getattr(response, "parts", None) or []:
            inline = getattr(part, "inline_data", None)
            if inline is None or getattr(inline, "data", None) is None:
                continue
            data = inline.data
            if isinstance(data, str):
                data = base64.b64decode(data)
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_bytes(data)
            return True
        return False

    # ----------------------------------------------------------------- tts
    def tts_client(self):
        """A v1beta client, required by the Gemini 3.x TTS models."""
        if not self.config.gemini_api_key:
            return None
        if self._tts_client is None:
            try:
                from google import genai
                from google.genai import types

                options = types.HttpOptions(api_version=self.config.tts_api_version)
                self._tts_client = genai.Client(api_key=self.config.gemini_api_key, http_options=options)
            except Exception:
                self._tts_client = self.client
        return self._tts_client
