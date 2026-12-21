"""Small LLM wrapper so the copilot doesn't depend on one provider (adapted from the M5 project).

Today: Google Gemini (free tier), key read from GEMINI_API_KEY in the project's .env file.
The key is never printed or logged. Other providers (Claude, a local Ollama model) can be added
by writing another class with the same .generate_json(system, user) method.
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:          # pragma: no cover
    pass


class LLMUnavailable(RuntimeError):
    """No key or no SDK: callers fall back to the deterministic template."""


def _parse_json(text: str) -> dict:
    text = text.strip()
    m = re.search(r"\{.*\}", text, re.S)          # tolerate ```json fences
    return json.loads(m.group(0) if m else text)


class GeminiLLM:
    provider = "gemini"
    SKIP = ("lite", "image", "tts", "live", "embedding", "audio", "exp", "thinking", "robotics", "computer")

    def __init__(self, model: str | None = None, temperature: float = 0.2, min_interval_s: float = 4.0):
        key = os.getenv("GEMINI_API_KEY", "").strip()
        if not key:
            raise LLMUnavailable("GEMINI_API_KEY is empty in .env")
        try:
            from google import genai
            from google.genai import types
        except ImportError as e:     # pragma: no cover
            raise LLMUnavailable("google-genai is not installed") from e
        self._types = types
        self.client = genai.Client(api_key=key)
        self.temperature = temperature
        self.min_interval_s = min_interval_s
        self._last_call = 0.0
        self.model = model or os.getenv("GEMINI_MODEL", "").strip() or self.pick_flash_model()
        self.fallbacks = [m for m in getattr(self, "_ranked", []) if m != self.model][:2]
        lite = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite").strip()
        if lite and lite != self.model:
            self.fallbacks.append(lite)          # last resort: a Flash-Lite model has its own free-tier quota

    def list_models(self) -> list[str]:
        names = []
        for m in self.client.models.list():
            actions = getattr(m, "supported_actions", None) or []
            if not actions or "generateContent" in actions:
                names.append(m.name.replace("models/", ""))
        return names

    def pick_flash_model(self) -> str:
        """Newest stable Flash model the key can use (preview only if there is no stable one)."""
        names = [n for n in self.list_models() if "flash" in n and not any(s in n for s in self.SKIP)]
        if not names:
            return "gemini-2.5-flash"
        def key(n):
            v = re.search(r"gemini-(\d+(?:\.\d+)?)", n)
            return (0 if "preview" in n else 1, float(v.group(1)) if v else 0, "latest" not in n, -len(n))
        self._ranked = sorted(names, key=key, reverse=True)
        return self._ranked[0]

    def generate_json(self, system: str, user: str, retries: int = 5) -> dict:
        cfg = self._types.GenerateContentConfig(
            system_instruction=system, temperature=self.temperature, response_mime_type="application/json")
        for attempt in range(retries):
            wait = self.min_interval_s - (time.time() - self._last_call)
            if wait > 0:
                time.sleep(wait)
            try:
                self._last_call = time.time()
                resp = self.client.models.generate_content(model=self.model, contents=user, config=cfg)
                return _parse_json(resp.text)
            except json.JSONDecodeError:
                if attempt == retries - 1:
                    raise
            except Exception as e:                       # rate limit / server errors: back off and retry
                code = getattr(e, "code", None) or getattr(e, "status_code", None)
                if code not in (429, 500, 502, 503, 504) or attempt == retries - 1:
                    raise RuntimeError(f"Gemini call failed ({code}): {type(e).__name__}") from None
                if (code == 429 or (code in (500, 502, 503, 504) and attempt >= 1)) and self.fallbacks:
                    self.model = self.fallbacks.pop(0)          # overloaded or out of quota: try the next model
                    print(f"  model busy ({code}); switching to {self.model}", flush=True)
                time.sleep(min(60, 8 * 2 ** attempt))
        raise RuntimeError("Gemini call failed after retries")


def get_llm(provider: str = "gemini", **kw):
    if provider == "gemini":
        return GeminiLLM(**kw)
    raise LLMUnavailable(f"provider '{provider}' not implemented yet")
