"""Shared LLM adapter for the English tutor project.

Default backend stays Ollama so the existing local flow keeps working.
Set TUTOR_BACKEND=gemini and GEMINI_API_KEY to route the same agent calls
through Gemini instead.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request


BACKEND = os.environ.get("TUTOR_BACKEND", os.environ.get("LLM_BACKEND", "ollama")).strip().lower()
OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = os.environ.get("TUTOR_MODEL", os.environ.get("OLLAMA_MODEL", "qwen2.5:7b"))

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
GEMINI_URL = os.environ.get(
    "GEMINI_URL",
    "https://generativelanguage.googleapis.com/v1beta",
).rstrip("/")


class LLMError(RuntimeError):
    pass


def chat(system: str, user: str, fmt: str = "", timeout: int = 300) -> str:
    """Return text from the configured LLM backend.

    fmt="json" asks the backend for JSON when supported and reinforces it in
    the prompt for Gemini.
    """
    backend = BACKEND
    if backend == "gemini":
        return gemini_chat(system, user, json_mode=(fmt == "json"), timeout=timeout)
    if backend == "ollama":
        return ollama_chat(system, user, fmt=fmt, timeout=timeout)
    raise LLMError(f"Unsupported TUTOR_BACKEND={backend!r}; use ollama or gemini")


def ollama_chat(system: str, user: str, fmt: str = "", timeout: int = 300) -> str:
    payload = {
        "model": OLLAMA_MODEL,
        "stream": False,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    if fmt:
        payload["format"] = fmt
    req = urllib.request.Request(
        f"{OLLAMA_HOST}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.load(r)
    except urllib.error.URLError as exc:
        raise LLMError(f"Ollama request failed: {exc}") from exc
    return data["message"]["content"]


def gemini_chat(system: str, user: str, json_mode: bool = False, timeout: int = 300) -> str:
    if not GEMINI_API_KEY:
        raise LLMError("GEMINI_API_KEY is not set")

    system_text = system.strip()
    user_text = user.strip()
    if json_mode:
        system_text = (
            system_text
            + "\n\nReturn only valid JSON. Do not wrap it in markdown fences."
        )

    payload = {
        "systemInstruction": {
            "parts": [{"text": system_text}],
        },
        "contents": [
            {
                "role": "user",
                "parts": [{"text": user_text}],
            }
        ],
        "generationConfig": {
            "temperature": float(os.environ.get("GEMINI_TEMPERATURE", "0.2")),
        },
    }
    if json_mode:
        payload["generationConfig"]["responseMimeType"] = "application/json"

    req = urllib.request.Request(
        f"{GEMINI_URL}/models/{GEMINI_MODEL}:generateContent",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": GEMINI_API_KEY,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.load(r)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise LLMError(f"Gemini HTTP {exc.code}: {detail[:500]}") from exc
    except urllib.error.URLError as exc:
        raise LLMError(f"Gemini request failed: {exc}") from exc

    try:
        parts = data["candidates"][0]["content"]["parts"]
        return "".join(str(part.get("text", "")) for part in parts).strip()
    except Exception as exc:
        raise LLMError(f"Unexpected Gemini response: {json.dumps(data)[:500]}") from exc
