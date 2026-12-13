"""OpenAI-compatible chat-completions adapter configured only by environment.

No API key is stored in the repository. A real request requires an operator-
configured secret and explicit endpoint/model settings.
"""
from __future__ import annotations
import json
import os
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


def call_configured_model(prompt: str, timeout: float = 30.0) -> str:
    api_key = os.environ.get("PLANET_TODAY_LLM_API_KEY", "").strip()
    base_url = os.environ.get("PLANET_TODAY_LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = os.environ.get("PLANET_TODAY_LLM_MODEL", "").strip()
    if not api_key:
        raise RuntimeError("PLANET_TODAY_LLM_API_KEY is not configured")
    if not model:
        raise RuntimeError("PLANET_TODAY_LLM_MODEL is not configured")
    if not base_url.startswith("https://"):
        raise ValueError("LLM API base URL must use HTTPS")
    payload = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": "Return only valid JSON. Follow the supplied evidence and citation constraints."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
    }).encode("utf-8")
    request = Request(base_url + "/chat/completions", data=payload, method="POST",
                      headers={"Authorization": "Bearer " + api_key,
                               "Content-Type": "application/json",
                               "Accept": "application/json"})
    try:
        with urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read(2_000_001).decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Configured LLM request failed: {type(exc).__name__}") from exc
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("LLM response did not contain a chat completion") from exc
