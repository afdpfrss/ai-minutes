"""コマンドライン: python -m app.cli samples/meeting.wav --out out --format md,docx,pdf"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import Settings
from .export import FORMATS, export
from .pipeline import run


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ai-minutes", description="会議の音声から議事録を作る")
    ap.add_argument("audio", help="音声ファイル(wav / mp3 / m4a など ffmpeg が読める形式)")
    ap.add_argument("--out", default="out", help="出力フォルダ")
    ap.add_argument("--format", default="md,docx,pdf", help=f"カンマ区切り({','.join(FORMATS)})")
    ap.add_argument("--stt", help="whisper-cpp | openai")
    ap.add_argument("--llm", help="ollama | openai | anthropic | gemini")
    ap.add_argument("--glossary", help="用語集(人名・専門用語。例: 司会 広報 テスト チラシ)")
    a = ap.parse_args(argv)

    settings = Settings.from_env()
    if a.stt:
        settings.stt_provider = a.stt
    if a.llm:
        settings.llm_provider = a.llm

    if a.glossary:
        settings.glossary = a.glossary

    def progress(msg, done, total):
        print(f"... {msg}", file=sys.stderr)

    minutes = run(a.audio, settings, progress=progress)
    stem = Path(a.audio).stem
    for fmt in [f.strip() for f in a.format.split(",") if f.strip()]:
        print(export(minutes, fmt, str(Path(a.out) / f"{stem}.{fmt}")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
