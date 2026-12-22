import time

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.web import create_app
from tests.conftest import FakeLLM, FakeTranscriber


@pytest.fixture
def client(tmp_path):
    app = create_app(Settings(data_dir=str(tmp_path)), transcriber=FakeTranscriber(), llm=FakeLLM())
    return TestClient(app)


def wait_done(client, job_id):
    for _ in range(50):
        j = client.get(f"/api/jobs/{job_id}").json()
        if j["status"] in ("done", "error"):
            return j
        time.sleep(0.05)
    raise AssertionError("timeout")


def test_index_and_health(client):
    assert "ai-minutes" in client.get("/").text
    assert client.get("/api/health").json()["ok"] is True


def test_upload_to_result_and_downloads(client):
    r = client.post("/api/jobs", files={"file": ("meeting.wav", b"dummy", "audio/wav")})
    assert r.status_code == 202
    job = wait_done(client, r.json()["id"])
    assert job["status"] == "done"
    m = job["minutes"]
    assert m["decisions"] == ["公開日は来月10日"]
    assert m["todos"][0]["owner"] == "田中"
    assert m["meta"]["source"] == "meeting.wav"
    jid = job["id"]
    md = client.get(f"/api/jobs/{jid}/download/md")
    assert md.status_code == 200 and "## ToDo" in md.text
    assert client.get(f"/api/jobs/{jid}/download/docx").content[:2] == b"PK"
    assert client.get(f"/api/jobs/{jid}/download/pdf").content[:4] == b"%PDF"


def test_errors(client):
    assert client.get("/api/jobs/none").status_code == 404
    assert client.post("/api/jobs", files={"file": ("a.wav", b"", "audio/wav")}).status_code == 400
    jid = client.post("/api/jobs", files={"file": ("a.wav", b"x", "audio/wav")}).json()["id"]
    wait_done(client, jid)
    assert client.get(f"/api/jobs/{jid}/download/xlsx").status_code == 400
    assert client.get("/api/jobs/zzz/download/md").status_code == 404


def test_pipeline_error_is_reported(tmp_path):
    class Boom:
        def transcribe(self, *a, **k):
            raise RuntimeError("壊れた音声")
    c = TestClient(create_app(Settings(data_dir=str(tmp_path)), transcriber=Boom(), llm=FakeLLM()))
    jid = c.post("/api/jobs", files={"file": ("a.wav", b"x", "audio/wav")}).json()["id"]
    j = wait_done(c, jid)
    assert j["status"] == "error" and "壊れた音声" in j["error"]
    assert c.get(f"/api/jobs/{jid}/download/md").status_code == 409


def test_audio_playback_and_static(client):
    jid = client.post("/api/jobs", files={"file": ("a.wav", b"RIFFdata", "audio/wav")}).json()["id"]
    wait_done(client, jid)
    a = client.get(f"/api/jobs/{jid}/audio")
    assert a.status_code == 200 and a.content == b"RIFFdata"
    assert client.get("/api/jobs/zzz/audio").status_code == 404
    assert client.get("/static/img/room.webp").status_code == 200
