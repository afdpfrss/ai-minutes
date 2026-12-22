from app import cli
from tests.conftest import FakeLLM, FakeTranscriber


def test_cli_writes_files(tmp_path, monkeypatch):
    import app.pipeline as pl
    monkeypatch.setattr(pl, "make_transcriber", lambda s: FakeTranscriber())
    monkeypatch.setattr(pl, "make_llm", lambda p: FakeLLM())
    audio = tmp_path / "kaigi.wav"
    audio.write_bytes(b"x")
    rc = cli.main([str(audio), "--out", str(tmp_path / "out"), "--format", "md,docx,pdf,json"])
    assert rc == 0
    for ext in ("md", "docx", "pdf", "json"):
        assert (tmp_path / "out" / f"kaigi.{ext}").stat().st_size > 0
