"""Provider-agnostic LLM clients.

Everything here is OPTIONAL. The default deterministic scorer never touches these.
Supported: Anthropic (SDK), Gemini (REST), OpenAI-compatible endpoints (OpenAI, Groq, Ollama).
Keys are read from the environment / .env only and are never logged.
"""

from __future__ import annotations

from typing import Mapping, Optional

import requests

DEFAULT_MODELS = {
    "anthropic": "claude-sonnet-4-5",
    "gemini": "gemini-2.0-flash",
    "openai": "gpt-4o-mini",
    "groq": "llama-3.3-70b-versatile",
    "ollama": "llama3.1",
}


class LLMError(RuntimeError):
    """Provider misconfiguration or a failed call. Messages never contain secrets."""


class Provider:
    name = "base"

    def __init__(self, model: str):
        self.model = model

    def complete(self, system: str, user: str, max_tokens: int = 1500) -> str:  # pragma: no cover - interface
        raise NotImplementedError


def _check(resp: requests.Response, label: str) -> None:
    if resp.status_code >= 400:
        snippet = resp.text[:200].replace("\n", " ")
        raise LLMError(f"{label} HTTP {resp.status_code}: {snippet}")


class AnthropicProvider(Provider):
    name = "anthropic"

    def __init__(self, api_key: str, model: str):
        super().__init__(model)
        try:
            import anthropic  # imported lazily so the default path needs no SDK
        except ImportError as exc:  # pragma: no cover
            raise LLMError("the 'anthropic' package is not installed") from exc
        self._client = anthropic.Anthropic(api_key=api_key)

    def complete(self, system: str, user: str, max_tokens: int = 1500) -> str:
        msg = self._client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return "".join(getattr(b, "text", "") for b in msg.content if getattr(b, "type", "") == "text")


class GeminiProvider(Provider):
    name = "gemini"

    def __init__(self, api_key: str, model: str):
        super().__init__(model)
        self._key = api_key

    def complete(self, system: str, user: str, max_tokens: int = 1500) -> str:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"maxOutputTokens": max_tokens, "temperature": 0.2},
        }
        resp = requests.post(url, json=body, headers={"x-goog-api-key": self._key}, timeout=90)
        _check(resp, "Gemini")
        data = resp.json()
        parts = data["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts)


class OpenAICompatProvider(Provider):
    def __init__(self, name: str, base_url: str, api_key: Optional[str], model: str):
        super().__init__(model)
        self.name = name
        self._base = base_url.rstrip("/")
        self._key = api_key

    def complete(self, system: str, user: str, max_tokens: int = 1500) -> str:
        headers = {"Content-Type": "application/json"}
        if self._key:
            headers["Authorization"] = f"Bearer {self._key}"
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.2,
            "max_tokens": max_tokens,
        }
        resp = requests.post(f"{self._base}/chat/completions", json=body, headers=headers, timeout=90)
        _check(resp, self.name)
        return resp.json()["choices"][0]["message"]["content"]


def build_provider(env: Mapping[str, str], name: Optional[str] = None) -> Optional[Provider]:
    """Return a configured provider, or None when no LLM is configured (keyless default)."""
    chosen = (name or env.get("LLM_PROVIDER") or "").strip().lower()
    if not chosen:
        if env.get("ANTHROPIC_API_KEY"):
            chosen = "anthropic"
        elif env.get("GEMINI_API_KEY"):
            chosen = "gemini"
        elif env.get("GROQ_API_KEY"):
            chosen = "groq"
        elif env.get("OPENAI_API_KEY"):
            chosen = "openai"
        else:
            return None
    if chosen not in DEFAULT_MODELS:
        raise LLMError(f"unknown LLM_PROVIDER '{chosen}' (use one of: {', '.join(DEFAULT_MODELS)})")
    model = (env.get("LLM_MODEL") or "").strip() or DEFAULT_MODELS[chosen]

    if chosen == "anthropic":
        key = env.get("ANTHROPIC_API_KEY", "")
        if not key:
            raise LLMError("ANTHROPIC_API_KEY is not set")
        return AnthropicProvider(key, model)
    if chosen == "gemini":
        key = env.get("GEMINI_API_KEY", "")
        if not key:
            raise LLMError("GEMINI_API_KEY is not set")
        return GeminiProvider(key, model)
    if chosen == "openai":
        key = env.get("OPENAI_API_KEY", "")
        if not key:
            raise LLMError("OPENAI_API_KEY is not set")
        base = env.get("OPENAI_BASE_URL") or "https://api.openai.com/v1"
        return OpenAICompatProvider("openai", base, key, model)
    if chosen == "groq":
        key = env.get("GROQ_API_KEY", "")
        if not key:
            raise LLMError("GROQ_API_KEY is not set")
        return OpenAICompatProvider("groq", "https://api.groq.com/openai/v1", key, model)
    # ollama: local, no key
    base = env.get("OLLAMA_BASE_URL") or "http://localhost:11434/v1"
    return OpenAICompatProvider("ollama", base, None, model)
