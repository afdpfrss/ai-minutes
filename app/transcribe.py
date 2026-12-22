"""文字起こし。whisper.cpp(ローカル)と OpenAI Whisper API(クラウド)を差し替えられる。"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Protocol

import httpx

from .models import Segment


class Transcriber(Protocol):
    def transcribe(self, audio_path: str, language: str = "ja", prompt: str = "") -> list[Segment]: ...


def to_wav16k(src: str, dst: str) -> None:
    """どんな形式の音声でも whisper.cpp が読める 16kHz モノラル WAV にそろえる。"""
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-ar", "16000", "-ac", "1", dst],
        check=True,
    )


def parse_whisper_cpp_json(data: dict) -> list[Segment]:
    segs = []
    for item in data.get("transcription", []):
        text = (item.get("text") or "").strip()
        if not text:
            continue
        off = item["offsets"]
        segs.append(Segment(off["from"] / 1000, off["to"] / 1000, text))
    return segs


class WhisperCppTranscriber:
    def __init__(self, binary: str = "whisper-cli", model: str = "models/ggml-small.bin"):
        self.binary = binary
        self.model = model

    def transcribe(self, audio_path: str, language: str = "ja", prompt: str = "") -> list[Segment]:
        """prompt に専門用語・人名・社名を書くと、聞き間違いが減る(用語集)。"""
        if not Path(self.model).exists():
            raise FileNotFoundError(
                f"モデルがありません: {self.model}(scripts/download_model.sh で取得してください)"
            )
        with tempfile.TemporaryDirectory() as tmp:
            wav = os.path.join(tmp, "in.wav")
            to_wav16k(audio_path, wav)
            prefix = os.path.join(tmp, "out")
            cmd = [self.binary, "-m", self.model, "-f", wav, "-l", language, "-oj", "-of", prefix, "-np"]
            if prompt:
                cmd += ["--prompt", prompt]
            subprocess.run(cmd, check=True, capture_output=True)
            with open(prefix + ".json", encoding="utf-8") as f:
                return parse_whisper_cpp_json(json.load(f))


class OpenAIWhisperTranscriber:
    """OpenAI の音声文字起こし API(whisper-1)。API キーは OPENAI_API_KEY。"""

    def __init__(self, api_key: str | None = None, base_url: str = "https://api.openai.com/v1",
                 model: str = "whisper-1", client: httpx.Client | None = None):
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.base_url = base_url
        self.model = model
        self.client = client or httpx.Client(timeout=600)

    def transcribe(self, audio_path: str, language: str = "ja", prompt: str = "") -> list[Segment]:
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY が設定されていません")
        with open(audio_path, "rb") as f:
            r = self.client.post(
                f"{self.base_url}/audio/transcriptions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                data={"model": self.model, "language": language, "response_format": "verbose_json",
                      **({"prompt": prompt} if prompt else {})},
                files={"file": (os.path.basename(audio_path), f)},
            )
        r.raise_for_status()
        return [
            Segment(s["start"], s["end"], s["text"].strip())
            for s in r.json().get("segments", []) if s["text"].strip()
        ]


def make_transcriber(settings) -> Transcriber:
    if settings.stt_provider == "openai":
        return OpenAIWhisperTranscriber()
    if settings.stt_provider == "whisper-cpp":
        return WhisperCppTranscriber(settings.whisper_bin, settings.whisper_model)
    raise ValueError(f"未対応の文字起こし: {settings.stt_provider}")
