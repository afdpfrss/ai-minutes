"""架空の会議の音声を作る(VOICEVOX ENGINE で話者を変えて読み上げ → FFmpeg でつなぐ)。

使い方:
  docker run --rm -d --name voicevox -p 127.0.0.1:50021:50021 voicevox/voicevox_engine:cpu-latest
  python scripts/make_sample.py samples/meeting.wav
  docker stop voicevox
クレジット: VOICEVOX:ずんだもん / VOICEVOX:四国めたん / VOICEVOX:春日部つむぎ
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import httpx

ENGINE = "http://127.0.0.1:50021"


def synth(text: str, speaker: int) -> bytes:
    q = httpx.post(f"{ENGINE}/audio_query", params={"text": text, "speaker": speaker}, timeout=60).json()
    r = httpx.post(f"{ENGINE}/synthesis", params={"speaker": speaker}, json=q, timeout=120)
    r.raise_for_status()
    return r.content


def main(out: str) -> None:
    script = json.loads((Path(__file__).parent / "sample_script.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        files = []
        for i, line in enumerate(script):
            p = Path(tmp) / f"{i:02d}.wav"
            p.write_bytes(synth(line["text"], line["id"]))
            files.append(p)
        # 発言の間に 0.6 秒の無音を入れてつなぐ
        sil = Path(tmp) / "sil.wav"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                        "anullsrc=r=24000:cl=mono", "-t", "0.6", str(sil)], check=True)
        lst = Path(tmp) / "list.txt"
        lst.write_text("".join(f"file '{f}'\nfile '{sil}'\n" for f in files), encoding="utf-8")
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                        "-ar", "16000", "-ac", "1", out], check=True)
    print("作成:", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "samples/meeting.wav")
