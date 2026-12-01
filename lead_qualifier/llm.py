"""Optional LLM rewrite of a draft DM.

Fully optional: the template engine in drafter.py is the default and the
only thing that runs without a key. If ``OPENAI_API_KEY`` is set (and
optionally ``OPENAI_BASE_URL`` for an OpenAI-compatible endpoint, and
``OPENAI_MODEL``, default ``gpt-4o-mini``), :func:`rewrite_with_llm`
sends the template draft plus the profile facts to the chat-completions
endpoint and returns a rewritten DM.

Rules for the rewrite prompt:
- rewrite only; do not add facts, links, prices, results or testimonials;
- keep it short (under 100 words), friendly, and in the same language;
- if the API call fails for any reason, the caller falls back to the
  template draft — an LLM failure must never break qualification.

Stdlib only: uses urllib, no extra dependencies.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

DEFAULT_MODEL = "gpt-4o-mini"
DEFAULT_BASE_URL = "https://api.openai.com/v1"


def llm_available() -> bool:
    """True only when an API key is configured."""
    return bool(os.environ.get("OPENAI_API_KEY"))


def rewrite_with_llm(draft: str, profile: dict[str, Any], timeout: int = 30) -> str | None:
    """Rewrite ``draft`` with an LLM. Returns None if unavailable / on error.

    Returns the rewritten text on success, None when there is no key or
    when the request fails (network, auth, bad response). Callers must
    fall back to the original draft when this returns None.
    """
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return None
    base_url = os.environ.get("OPENAI_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    model = os.environ.get("OPENAI_MODEL", DEFAULT_MODEL)
    facts = {k: v for k, v in (profile or {}).items() if v not in (None, "")}

    system = (
        "You rewrite short outreach DMs for a freelancer. Rules: use ONLY "
        "the facts in the profile below — never invent a website, service, "
        "price, result or testimonial. Keep it under 100 words, friendly, "
        "and personal. Do not add any link or URL."
    )
    user = (
        f"Profile facts (JSON): {json.dumps(facts)}\n\n"
        f"Draft to rewrite:\n{draft}\n\n"
        "Return only the rewritten DM, nothing else."
    )
    payload = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0.7,
    }).encode("utf-8")

    request = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
        text = body["choices"][0]["message"]["content"].strip()
        return text or None
    except (urllib.error.URLError, urllib.error.HTTPError, KeyError,
            IndexError, ValueError, json.JSONDecodeError):
        return None
