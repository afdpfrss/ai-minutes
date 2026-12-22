"""LLM クライアント。Ollama(ローカル)/ OpenAI / Claude / Gemini を同じ形で呼べる。

どれも `complete_json(system, user) -> str`(JSON 文字列)だけを提供する。
"""
from __future__ import annotations

import os
from typing import Protocol

import httpx


class LLM(Protocol):
    name: str

    def complete_json(self, system: str, user: str) -> str: ...


class OllamaLLM:
    def __init__(self, model: str | None = None, host: str | None = None, client: httpx.Client | None = None):
        self.model = model or os.environ.get("OLLAMA_MODEL", "qwen2.5:3b")
        self.host = host or os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
        self.client = client or httpx.Client(timeout=600)
        self.name = f"ollama:{self.model}"

    def complete_json(self, system: str, user: str) -> str:
        r = self.client.post(f"{self.host}/api/chat", json={
            "model": self.model, "stream": False, "format": "json",
            "options": {"temperature": 0.1},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        })
        r.raise_for_status()
        return r.json()["message"]["content"]


class OpenAILLM:
    def __init__(self, model: str | None = None, api_key: str | None = None,
                 base_url: str = "https://api.openai.com/v1", client: httpx.Client | None = None):
        self.model = model or os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.base_url = base_url
        self.client = client or httpx.Client(timeout=300)
        self.name = f"openai:{self.model}"

    def complete_json(self, system: str, user: str) -> str:
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY が設定されていません")
        r = self.client.post(f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"model": self.model, "temperature": 0.1,
                  "response_format": {"type": "json_object"},
                  "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]


class AnthropicLLM:
    def __init__(self, model: str | None = None, api_key: str | None = None,
                 client: httpx.Client | None = None):
        self.model = model or os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-5")
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
        self.client = client or httpx.Client(timeout=300)
        self.name = f"anthropic:{self.model}"

    def complete_json(self, system: str, user: str) -> str:
        if not self.api_key:
            raise RuntimeError("ANTHROPIC_API_KEY が設定されていません")
        r = self.client.post("https://api.anthropic.com/v1/messages",
            headers={"x-api-key": self.api_key, "anthropic-version": "2023-06-01"},
            json={"model": self.model, "max_tokens": 2048, "temperature": 0.1,
                  "system": system + "\nJSON オブジェクトだけを出力してください。",
                  "messages": [{"role": "user", "content": user}]})
        r.raise_for_status()
        return "".join(b.get("text", "") for b in r.json()["content"])


class GeminiLLM:
    def __init__(self, model: str | None = None, api_key: str | None = None,
                 client: httpx.Client | None = None):
        self.model = model or os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "")
        self.client = client or httpx.Client(timeout=300)
        self.name = f"gemini:{self.model}"

    def complete_json(self, system: str, user: str) -> str:
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY が設定されていません")
        r = self.client.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
            headers={"x-goog-api-key": self.api_key},
            json={"systemInstruction": {"parts": [{"text": system}]},
                  "contents": [{"role": "user", "parts": [{"text": user}]}],
                  "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"}})
        r.raise_for_status()
        return r.json()["candidates"][0]["content"]["parts"][0]["text"]


PROVIDERS = {"ollama": OllamaLLM, "openai": OpenAILLM, "anthropic": AnthropicLLM, "gemini": GeminiLLM}


def make_llm(provider: str) -> LLM:
    try:
        return PROVIDERS[provider]()
    except KeyError:
        raise ValueError(f"未対応の LLM: {provider}(選べるのは {', '.join(PROVIDERS)})") from None
