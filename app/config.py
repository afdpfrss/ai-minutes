"""設定。すべて環境変数で切り替える(API キーはコードに書かない)。"""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class Settings:
    stt_provider: str = "whisper-cpp"      # whisper-cpp | openai
    llm_provider: str = "ollama"           # ollama | openai | anthropic | gemini
    whisper_bin: str = "whisper-cli"
    whisper_model: str = "models/ggml-small.bin"
    language: str = "ja"
    chunk_chars: int = 3000                # 要約1回あたりの文字数の上限
    data_dir: str = "data"
    glossary: str = ""                     # 文字起こしの用語集(人名・社名・専門用語)

    @classmethod
    def from_env(cls) -> "Settings":
        e = os.environ.get
        return cls(
            stt_provider=e("AIM_STT", "whisper-cpp"),
            llm_provider=e("AIM_LLM", "ollama"),
            whisper_bin=e("AIM_WHISPER_BIN", "whisper-cli"),
            whisper_model=e("AIM_WHISPER_MODEL", "models/ggml-small.bin"),
            language=e("AIM_LANG", "ja"),
            chunk_chars=int(e("AIM_CHUNK_CHARS", "3000")),
            data_dir=e("AIM_DATA_DIR", "data"),
            glossary=e("AIM_GLOSSARY", ""),
        )
