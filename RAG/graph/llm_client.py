from __future__ import annotations

import json
import os
from typing import Any, Iterator

import httpx

from core.config import LLM_MODEL, OPENAI_BASE_URL, OPENAI_MODEL


class RuntimeLLMConfig:
    """Thread-safe runtime LLM settings (env defaults + optional Settings UI overrides)."""

    def __init__(self) -> None:
        self.provider: str = os.getenv("LLM_PROVIDER", "auto").strip().lower()
        self.gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
        self.gemini_model: str = LLM_MODEL
        self.openai_api_key: str = os.getenv("OPENAI_API_KEY", "").strip()
        self.openai_model: str = OPENAI_MODEL
        self.openai_base_url: str = OPENAI_BASE_URL

    def active_provider(self) -> str:
        if self.provider == "gemini":
            return f"gemini:{self.gemini_model}" if self.gemini_api_key else "unconfigured"
        if self.provider == "openai":
            return f"openai:{self.openai_model}" if self.openai_api_key else "unconfigured"
        if self.gemini_api_key:
            return f"gemini:{self.gemini_model}"
        if self.openai_api_key:
            return f"openai:{self.openai_model}"
        return "unconfigured"

    def is_ready(self) -> bool:
        return self.active_provider() != "unconfigured"

    def public_status(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "active_provider": self.active_provider(),
            "ready": self.is_ready(),
            "gemini_configured": bool(self.gemini_api_key),
            "gemini_model": self.gemini_model,
            "openai_configured": bool(self.openai_api_key),
            "openai_model": self.openai_model,
            "openai_base_url": self.openai_base_url,
        }


runtime_llm_config = RuntimeLLMConfig()


class MultiProviderLLM:
    """
    Production streaming LLM client for Aura.
    Uses real Google Gemini or OpenAI-compatible APIs — NO fake/demo fallback answers.
    If no API key is configured, returns an explicit setup message while keeping
    real hybrid retrieval & passage citations active.
    """

    def __init__(self, config: RuntimeLLMConfig | None = None):
        self.config = config or runtime_llm_config

    @property
    def active_provider(self) -> str:
        return self.config.active_provider()

    def stream_text(
        self,
        prompt: str,
        system_prompt: str = "",
        query: str = "",
        sources: list[dict[str, Any]] | None = None,
        intent: str = "general",
    ) -> Iterator[str]:
        active = self.config.active_provider()
        if active.startswith("gemini:") and self.config.gemini_api_key:
            yield from self._stream_gemini(prompt, system_prompt)
            return

        if active.startswith("openai:") and self.config.openai_api_key:
            yield from self._stream_openai(prompt, system_prompt)
            return

        # Honest, transparent message — zero fake/demo answer generation!
        count = len(sources or [])
        if count > 0:
            yield (
                f"No LLM API key is configured yet, so I cannot generate a synthesized answer. "
                f"However, hybrid retrieval found **{count} matching passage(s)** in your workspace — "
                f"open the **Sources** panel on the right to inspect them.\n\n"
                f"To enable grounded AI answers, open **Settings** and add your **`GEMINI_API_KEY`** "
                f"(or an OpenAI-compatible API key), or set it in your `.env` / Railway environment variables."
            )
        else:
            yield (
                "No LLM API key is configured yet. Open **Settings** and add your "
                "**`GEMINI_API_KEY`** (or an OpenAI-compatible API key) — or set it in your "
                "`.env` / Railway environment variables — to chat with Aura."
            )

    def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        query: str = "",
        sources: list[dict[str, Any]] | None = None,
        intent: str = "general",
    ) -> str:
        return "".join(
            self.stream_text(
                prompt=prompt,
                system_prompt=system_prompt,
                query=query,
                sources=sources,
                intent=intent,
            )
        ).strip()

    def test_connection(self) -> dict[str, Any]:
        """Verify live connectivity to the currently configured LLM provider."""
        active = self.config.active_provider()
        if active == "unconfigured":
            return {"ok": False, "provider": active, "error": "No API key configured."}
        try:
            reply = self.generate(prompt="Reply with the single word: OK", system_prompt="Be concise.")
            return {"ok": True, "provider": active, "reply": reply[:80]}
        except Exception as exc:
            return {"ok": False, "provider": active, "error": str(exc)}

    def _stream_gemini(self, prompt: str, system_prompt: str) -> Iterator[str]:
        model = self.config.gemini_model
        key = self.config.gemini_api_key
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}"
            f":streamGenerateContent?alt=sse&key={key}"
        )
        payload: dict[str, Any] = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 2048},
        }
        if system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}

        with httpx.Client(timeout=60.0) as client:
            with client.stream("POST", url, json=payload) as resp:
                if resp.status_code != 200:
                    body = resp.read().decode("utf-8", errors="ignore")
                    try:
                        err_msg = json.loads(body).get("error", {}).get("message", body)
                    except Exception:
                        err_msg = body
                    raise RuntimeError(f"Gemini API error ({resp.status_code}): {err_msg[:300]}")
                for line in resp.iter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    raw = line[5:].strip()
                    if not raw or raw == "[DONE]":
                        continue
                    data = json.loads(raw)
                    for cand in data.get("candidates", []):
                        for part in cand.get("content", {}).get("parts", []):
                            text = part.get("text")
                            if text:
                                yield text

    def _stream_openai(self, prompt: str, system_prompt: str) -> Iterator[str]:
        url = f"{self.config.openai_base_url.rstrip('/')}/chat/completions"
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        payload = {
            "model": self.config.openai_model,
            "messages": messages,
            "temperature": 0.2,
            "stream": True,
        }
        headers = {"Authorization": f"Bearer {self.config.openai_api_key}"}

        with httpx.Client(timeout=60.0) as client:
            with client.stream("POST", url, json=payload, headers=headers) as resp:
                if resp.status_code != 200:
                    body = resp.read().decode("utf-8", errors="ignore")
                    raise RuntimeError(f"OpenAI-compatible API error ({resp.status_code}): {body[:300]}")
                for line in resp.iter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    raw = line[5:].strip()
                    if raw == "[DONE]":
                        break
                    data = json.loads(raw)
                    for choice in data.get("choices", []):
                        delta = choice.get("delta", {}).get("content")
                        if delta:
                            yield delta
