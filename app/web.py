"""Web 画面と API(FastAPI)。アップロード → 進み具合 → 結果の表示とダウンロード。"""
from __future__ import annotations

import json
import threading
import uuid
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from .config import Settings
from .export import FORMATS, export
from .models import Minutes
from .pipeline import run

STATIC = Path(__file__).parent / "static"
MAX_BYTES = 200 * 1024 * 1024


def create_app(settings: Settings | None = None, transcriber=None, llm=None) -> FastAPI:
    """transcriber / llm を渡すと差し替えられる(テストではモックを渡す)。"""
    settings = settings or Settings.from_env()
    data_dir = Path(settings.data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    jobs: dict[str, dict] = {}
    app = FastAPI(title="ai-minutes")
    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    def worker(job_id: str, path: str) -> None:
        job = jobs[job_id]

        def progress(msg, done, total):
            job.update(stage=msg, done=done, total=total)

        try:
            job["status"] = "running"
            minutes = run(path, settings, transcriber=transcriber, llm=llm, progress=progress)
            minutes.meta["source"] = job["filename"]
            job["minutes"] = minutes
            job.update(status="done", stage="完了")
        except Exception as e:  # 画面にエラーを出す
            job.update(status="error", error=str(e))

    @app.get("/", response_class=HTMLResponse)
    def index():
        return (STATIC / "index.html").read_text(encoding="utf-8")

    @app.get("/api/health")
    def health():
        return {"ok": True, "stt": settings.stt_provider, "llm": settings.llm_provider}

    @app.post("/api/jobs", status_code=202)
    async def create_job(file: UploadFile = File(...)):
        body = await file.read()
        if not body:
            raise HTTPException(400, "空のファイルです")
        if len(body) > MAX_BYTES:
            raise HTTPException(413, "ファイルが大きすぎます(200MB まで)")
        job_id = uuid.uuid4().hex[:12]
        suffix = Path(file.filename or "audio").suffix or ".bin"
        path = data_dir / f"{job_id}{suffix}"
        path.write_bytes(body)
        jobs[job_id] = {"id": job_id, "status": "queued", "stage": "待機中", "done": 0, "total": 1,
                        "filename": file.filename or path.name, "audio": str(path)}
        threading.Thread(target=worker, args=(job_id, str(path)), daemon=True).start()
        return {"id": job_id}

    def view(job: dict) -> dict:
        out = {k: job[k] for k in ("id", "status", "stage", "done", "total", "filename") if k in job}
        if job.get("error"):
            out["error"] = job["error"]
        if job["status"] == "done":
            out["minutes"] = job["minutes"].to_dict()
        return out

    @app.get("/api/jobs/{job_id}")
    def get_job(job_id: str):
        if job_id not in jobs:
            raise HTTPException(404, "ジョブが見つかりません")
        return view(jobs[job_id])

    @app.get("/api/jobs/{job_id}/audio")
    def audio(job_id: str):
        """画面の再生プレーヤー用。アップロードされた音声をそのまま返す(Range 対応)。"""
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(404, "ジョブが見つかりません")
        return FileResponse(job["audio"])

    @app.get("/api/jobs/{job_id}/download/{fmt}")
    def download(job_id: str, fmt: str):
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(404, "ジョブが見つかりません")
        if fmt not in FORMATS:
            raise HTTPException(400, f"形式は {', '.join(FORMATS)} から選んでください")
        if job["status"] != "done":
            raise HTTPException(409, "まだ完了していません")
        m: Minutes = job["minutes"]
        path = data_dir / f"{job_id}.{fmt}"
        export(m, fmt, str(path))
        return FileResponse(path, filename=f"{Path(job['filename']).stem}-議事録.{fmt}")

    return app


def app_factory() -> FastAPI:
    return create_app()
