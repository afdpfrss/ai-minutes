"""外部 API はモック(httpx.MockTransport)で確かめる。キーも通信も要らない。"""
import json

import httpx
import pytest

from app.llm import AnthropicLLM, GeminiLLM, OllamaLLM, OpenAILLM, make_llm
from app.transcribe import OpenAIWhisperTranscriber, parse_whisper_cpp_json


def client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_ollama_request_and_response():
    seen = {}

    def h(req):
        seen["body"] = json.loads(req.content)
        return httpx.Response(200, json={"message": {"content": '{"summary":"ok"}'}})
    out = OllamaLLM(model="m", host="http://x", client=client(h)).complete_json("sys", "usr")
    assert out == '{"summary":"ok"}'
    assert seen["body"]["format"] == "json" and seen["body"]["messages"][1]["content"] == "usr"


def test_openai_uses_bearer_and_json_mode():
    seen = {}

    def h(req):
        seen["auth"] = req.headers["authorization"]
        seen["body"] = json.loads(req.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})
    OpenAILLM(api_key="k", client=client(h)).complete_json("s", "u")
    assert seen["auth"] == "Bearer k" and seen["body"]["response_format"] == {"type": "json_object"}


def test_anthropic_headers_and_parse():
    def h(req):
        assert req.headers["x-api-key"] == "k" and "anthropic-version" in req.headers
        return httpx.Response(200, json={"content": [{"type": "text", "text": '{"a":1}'}]})
    assert AnthropicLLM(api_key="k", client=client(h)).complete_json("s", "u") == '{"a":1}'


def test_gemini_parse():
    def h(req):
        assert req.headers["x-goog-api-key"] == "k"
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "{}"}]}}]})
    assert GeminiLLM(api_key="k", client=client(h)).complete_json("s", "u") == "{}"


@pytest.mark.parametrize("cls", [OpenAILLM, AnthropicLLM, GeminiLLM])
def test_missing_key_is_clear_error(cls, monkeypatch):
    for k in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(RuntimeError, match="API_KEY"):
        cls().complete_json("s", "u")


def test_make_llm_unknown():
    assert make_llm("ollama").name.startswith("ollama:")
    with pytest.raises(ValueError):
        make_llm("nope")


def test_openai_whisper_segments(tmp_path):
    audio = tmp_path / "a.wav"
    audio.write_bytes(b"RIFF")

    def h(req):
        assert b"verbose_json" in req.content
        return httpx.Response(200, json={"segments": [
            {"start": 0.0, "end": 2.5, "text": " こんにちは "}, {"start": 2.5, "end": 3, "text": " "}]})
    segs = OpenAIWhisperTranscriber(api_key="k", client=client(h)).transcribe(str(audio))
    assert [(s.start, s.text) for s in segs] == [(0.0, "こんにちは")]


def test_parse_whisper_cpp_json():
    data = {"transcription": [
        {"offsets": {"from": 0, "to": 1500}, "text": " はじめます。"},
        {"offsets": {"from": 1500, "to": 2000}, "text": "  "}]}
    segs = parse_whisper_cpp_json(data)
    assert len(segs) == 1 and segs[0].end == 1.5 and segs[0].text == "はじめます。"
