"""音声 → 文字起こし → 要約・抽出 の一連の流れ。Web と CLI が共有する。"""
from __future__ import annotations

import os
from typing import Callable

from .config import Settings
from .llm import LLM, make_llm
from .models import Minutes
from .summarize import summarize
from .transcribe import Transcriber, make_transcriber

Progress = Callable[[str, int, int], None]  # (段階の説明, 完了数, 全体数)


def run(audio_path: str, settings: Settings | None = None, transcriber: Transcriber | None = None,
        llm: LLM | None = None, progress: Progress | None = None) -> Minutes:
    s = settings or Settings.from_env()
    transcriber = transcriber or make_transcriber(s)
    llm = llm or make_llm(s.llm_provider)
    note = progress or (lambda *_: None)
    note("文字起こし中", 0, 1)
    segments = transcriber.transcribe(audio_path, s.language, s.glossary)
    note("文字起こし完了", 1, 1)
    minutes = summarize(segments, llm, s.chunk_chars, progress=progress)
    minutes.meta["source"] = os.path.basename(audio_path)
    minutes.meta["stt"] = type(transcriber).__name__
    return minutes
