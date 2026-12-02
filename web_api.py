import asyncio
from dataclasses import dataclass, field
import json
import mimetypes
import os
import queue
import threading
import time
import uuid

import cv2
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import uvicorn

from main import _get_version, resolve_model_path, resolve_output_dir
from reporter import IncidentReporter
from rules import CrimeRuleEvaluator
from streamer import stream_frames
from tracker import ObjectTracker


ALLOWED_VIDEO_EXTS = {".mp4", ".avi", ".mkv", ".mov"}
TERMINAL_STATES = {"done", "error", "cancelled"}
WEB_OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web", "out")

_dialog_lock = threading.Lock()
_jobs_lock = threading.Lock()
_jobs: dict[str, "ScanJob"] = {}


def _get_snapshots_root() -> str:
    """Mengembalikan direktori root penyimpanan snapshot web."""
    custom_dir = os.environ.get("ISEEU_WEB_SNAPSHOTS_DIR")
    root = custom_dir if custom_dir else os.path.join(resolve_output_dir(None), "web_snapshots")
    os.makedirs(root, exist_ok=True)
    return os.path.abspath(root)


def _validate_video_path(raw_path: str) -> str:
    """Memvalidasi keberadaan dan ekstensi berkas video lokal."""
    if not raw_path or not raw_path.strip():
        raise HTTPException(status_code=400, detail="Path video tidak boleh kosong.")

    abs_path = os.path.abspath(raw_path.strip().strip('"'))
    if not os.path.isfile(abs_path):
        raise HTTPException(status_code=404, detail=f"Berkas video tidak ditemukan: {abs_path}")

    ext = os.path.splitext(abs_path)[1].lower()
    if ext not in ALLOWED_VIDEO_EXTS:
        raise HTTPException(
            status_code=400,
            detail=f"Format video tidak didukung ({ext}). Gunakan: {', '.join(sorted(ALLOWED_VIDEO_EXTS))}",
        )
    return abs_path


def _probe_video_metadata(video_path: str) -> dict:
    """Membaca metadata dasar berkas video via OpenCV."""
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise HTTPException(status_code=400, detail=f"Tidak dapat membuka video: {video_path}")

    try:
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        if fps <= 0 or fps != fps:
            fps = 25.0
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or 0
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or 0
        duration_sec = round(frame_count / fps, 2) if frame_count > 0 and fps > 0 else 0.0
    finally:
        cap.release()

    return {
        "videoPath": video_path,
        "fileName": os.path.basename(video_path),
        "durationSec": duration_sec,
        "width": width,
        "height": height,
        "fps": round(fps, 2),
    }


def _open_file_dialog() -> str:
    """Membuka dialog pilih berkas video asli OS (mengembalikan path lokal atau string kosong)."""
    import tkinter as tk
    from tkinter import filedialog

    with _dialog_lock:
        root = tk.Tk()
        try:
            root.withdraw()
            root.attributes("-topmost", True)
            selected = filedialog.askopenfilename(
                title="Pilih Rekaman CCTV - i-see-u",
                filetypes=[
                    ("Berkas Video", "*.mp4 *.avi *.mkv *.mov"),
                    ("Semua Berkas", "*.*"),
                ],
            )
            return selected or ""
        finally:
            try:
                root.destroy()
            except Exception:
                pass


def _timestamp_to_seconds(ts: str) -> float:
    """Mengonversi stempel waktu HH:MM:SS menjadi detik."""
    parts = ts.split(":")
    try:
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
        if len(parts) == 2:
            return int(parts[0]) * 60 + float(parts[1])
    except ValueError:
        pass
    return 0.0


def _event_severity(event_type: str) -> str:
    """Memetakan jenis event ke tingkat keparahan badge UI."""
    if event_type == "THEFT_REMOVAL":
        return "danger"
    if event_type in {"LOITERING", "INTRUSION"}:
        return "warning"
    return "info"


@dataclass
class ScanJob:
    job_id: str
    video_path: str
    fps: int = 3
    conf: float = 0.25
    state: str = "running"
    progress: float = 0.0
    processed_frames: int = 0
    total_frames: int = 0
    current_fps: float = 0.0
    error: str | None = None
    incidents: list[dict] = field(default_factory=list)
    cancel_event: threading.Event = field(default_factory=threading.Event)
    subscribers: list[queue.Queue] = field(default_factory=list)
    lock: threading.Lock = field(default_factory=threading.Lock)

    def to_status_dict(self) -> dict:
        with self.lock:
            return {
                "jobId": self.job_id,
                "state": self.state,
                "progress": round(self.progress, 4),
                "processedFrames": self.processed_frames,
                "totalFrames": self.total_frames,
                "fps": self.current_fps,
                "error": self.error,
            }

    def subscribe(self) -> tuple[queue.Queue, dict, list[dict]]:
        q: queue.Queue = queue.Queue()
        with self.lock:
            status = {
                "jobId": self.job_id,
                "state": self.state,
                "progress": round(self.progress, 4),
                "processedFrames": self.processed_frames,
                "totalFrames": self.total_frames,
                "fps": self.current_fps,
                "error": self.error,
            }
            incidents_copy = list(self.incidents)
            if self.state not in TERMINAL_STATES:
                self.subscribers.append(q)
        return q, status, incidents_copy

    def unsubscribe(self, q: queue.Queue) -> None:
        with self.lock:
            if q in self.subscribers:
                self.subscribers.remove(q)

    def publish(self, event_name: str, payload: dict) -> None:
        with self.lock:
            subs = list(self.subscribers)
        for q in subs:
            q.put((event_name, payload))


def _save_snapshot(frame, incident: dict, job_id: str, seq_idx: int) -> str:
    """Menyimpan snapshot insiden dengan penanda kotak dan mengembalikan URL relatif."""
    job_dir = os.path.join(_get_snapshots_root(), job_id)
    os.makedirs(job_dir, exist_ok=True)

    timestamp = incident.get("timestamp", "00:00:00")
    event_type = incident.get("event_type", "UNKNOWN")
    target_id = incident.get("target_id", "None")
    person_id = incident.get("person_id", "None")
    bbox = incident.get("bbox_highlight")

    filename = f"{seq_idx:04d}_{timestamp.replace(':', '_')}_{event_type}_{target_id}.jpg"
    file_path = os.path.join(job_dir, filename)

    if frame is not None:
        annotated = frame.copy()
        if bbox and len(bbox) == 4:
            x1, y1, x2, y2 = map(int, bbox)
            cv2.rectangle(annotated, (x1, y1), (x2, y2), (0, 0, 255), 3)
            label = f"{event_type} (T:{target_id}, P:{person_id})"
            cv2.putText(
                annotated,
                label,
                (x1, max(y1 - 10, 10)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 0, 255),
                2,
            )
        cv2.imwrite(file_path, annotated)

    return f"/snapshots/{job_id}/{filename}"


def _run_scan_job(job: ScanJob) -> None:
    """Menjalankan pipeline deteksi i-see-u di thread latar belakang untuk satu job web."""
    try:
        cap = cv2.VideoCapture(job.video_path)
        total_frames = 0
        if cap.isOpened():
            fc = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
            vid_fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
            if vid_fps <= 0 or vid_fps != vid_fps:
                vid_fps = 25.0
            step = max(1, round(vid_fps / max(job.fps, 1)))
            total_frames = fc // step
            cap.release()

        with job.lock:
            job.total_frames = total_frames
        job.publish("status", job.to_status_dict())

        model_path = resolve_model_path(None)
        tracker = ObjectTracker(model_path=model_path, conf_thresh=job.conf)
        evaluator = CrimeRuleEvaluator()

        started_at = time.monotonic()
        last_emit = 0.0
        processed = 0
        incident_seq = 0

        for _frame_idx, timestamp_str, frame, has_motion in stream_frames(
            job.video_path, sample_fps=job.fps
        ):
            if job.cancel_event.is_set():
                with job.lock:
                    job.state = "cancelled"
                final_status = job.to_status_dict()
                job.publish("status", final_status)
                job.publish("done", final_status)
                return

            processed += 1
            elapsed = max(time.monotonic() - started_at, 1e-6)
            live_fps = round(processed / elapsed, 1)
            progress = min(processed / total_frames, 0.99) if total_frames > 0 else 0.0

            with job.lock:
                job.processed_frames = processed
                job.current_fps = live_fps
                job.progress = progress

            now = time.monotonic()
            if processed == 1 or (now - last_emit) >= 0.2:
                last_emit = now
                job.publish("status", job.to_status_dict())

            if not has_motion:
                continue

            detections = tracker.update(frame)
            incidents = evaluator.evaluate(detections, timestamp_str)

            for inc in incidents:
                incident_seq += 1
                snapshot_url = _save_snapshot(frame, inc, job.job_id, incident_seq)
                event_type = str(inc.get("event_type", "UNKNOWN"))
                raw_target_id = inc.get("target_id")
                raw_person_id = inc.get("person_id")

                payload = {
                    "id": str(uuid.uuid4()),
                    "timestamp": str(inc.get("timestamp", timestamp_str)),
                    "timestampSec": _timestamp_to_seconds(str(inc.get("timestamp", timestamp_str))),
                    "eventType": event_type,
                    "eventLabel": IncidentReporter._format_event_label(event_type),
                    "severity": _event_severity(event_type),
                    "targetObject": str(inc.get("target_object", "unknown")),
                    "targetId": raw_target_id if isinstance(raw_target_id, int) and raw_target_id >= 0 else None,
                    "personId": raw_person_id if isinstance(raw_person_id, int) and raw_person_id >= 0 else None,
                    "snapshotUrl": snapshot_url,
                }
                with job.lock:
                    job.incidents.append(payload)
                job.publish("incident", payload)

        with job.lock:
            job.state = "done"
            job.progress = 1.0
            if job.total_frames < processed:
                job.total_frames = processed

        final_status = job.to_status_dict()
        job.publish("status", final_status)
        job.publish("done", final_status)
    except Exception as exc:
        with job.lock:
            job.state = "error"
            job.error = str(exc)
        final_status = job.to_status_dict()
        job.publish("status", final_status)
        job.publish("done", final_status)


class VideoInfoRequest(BaseModel):
    videoPath: str


class ScanRequest(BaseModel):
    videoPath: str
    fps: int = Field(default=3, ge=1, le=30)
    conf: float = Field(default=0.25, gt=0.0, le=1.0)


app = FastAPI(title="i-see-u Local API", version=_get_version())

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check():
    return {"status": "ok", "version": _get_version()}


@app.post("/api/pick-file")
async def pick_file():
    selected_path = await asyncio.to_thread(_open_file_dialog)
    if not selected_path:
        return {"cancelled": True, "videoPath": None}
    abs_path = _validate_video_path(selected_path)
    meta = _probe_video_metadata(abs_path)
    return {"cancelled": False, **meta}


@app.post("/api/video-info")
def video_info(payload: VideoInfoRequest):
    abs_path = _validate_video_path(payload.videoPath)
    return _probe_video_metadata(abs_path)


@app.get("/api/video")
def stream_local_video(request: Request, path: str = Query(..., description="Path berkas video lokal")):
    abs_path = _validate_video_path(path)
    file_size = os.path.getsize(abs_path)
    content_type = mimetypes.guess_type(abs_path)[0] or "video/mp4"
    range_header = request.headers.get("range")

    def iter_file(start: int, end: int, chunk_size: int = 1024 * 1024):
        with open(abs_path, "rb") as f:
            f.seek(start)
            remaining = end - start + 1
            while remaining > 0:
                data = f.read(min(chunk_size, remaining))
                if not data:
                    break
                remaining -= len(data)
                yield data

    if not range_header:
        return StreamingResponse(
            iter_file(0, max(file_size - 1, 0)),
            status_code=200,
            media_type=content_type,
            headers={
                "Accept-Ranges": "bytes",
                "Content-Length": str(file_size),
            },
        )

    if not range_header.startswith("bytes="):
        raise HTTPException(status_code=416, detail="Header Range tidak valid.")

    range_spec = range_header[6:].split(",", 1)[0].strip()
    if "-" not in range_spec:
        raise HTTPException(status_code=416, detail="Header Range tidak valid.")

    start_str, end_str = range_spec.split("-", 1)
    try:
        if start_str == "":
            suffix_len = int(end_str)
            start = max(file_size - suffix_len, 0)
            end = file_size - 1
        else:
            start = int(start_str)
            end = int(end_str) if end_str else file_size - 1
    except ValueError as exc:
        raise HTTPException(status_code=416, detail="Nilai Range tidak valid.") from exc

    if file_size == 0 or start < 0 or start >= file_size or end < start:
        raise HTTPException(
            status_code=416,
            detail="Requested range not satisfiable",
            headers={"Content-Range": f"bytes */{file_size}"},
        )

    end = min(end, file_size - 1)
    content_length = end - start + 1
    return StreamingResponse(
        iter_file(start, end),
        status_code=206,
        media_type=content_type,
        headers={
            "Content-Range": f"bytes {start}-{end}/{file_size}",
            "Accept-Ranges": "bytes",
            "Content-Length": str(content_length),
        },
    )


@app.post("/api/scan")
def start_scan(payload: ScanRequest):
    abs_path = _validate_video_path(payload.videoPath)
    job_id = uuid.uuid4().hex[:12]
    job = ScanJob(
        job_id=job_id,
        video_path=abs_path,
        fps=payload.fps,
        conf=payload.conf,
    )
    with _jobs_lock:
        _jobs[job_id] = job

    thread = threading.Thread(target=_run_scan_job, args=(job,), daemon=True)
    thread.start()
    return {"jobId": job_id}


@app.get("/api/scan/{job_id}")
def get_scan_result(job_id: str):
    with _jobs_lock:
        job = _jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job pemindaian tidak ditemukan.")
    with job.lock:
        incidents = list(job.incidents)
    return {"status": job.to_status_dict(), "incidents": incidents}


@app.get("/api/scan/{job_id}/events")
async def scan_events(job_id: str):
    with _jobs_lock:
        job = _jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job pemindaian tidak ditemukan.")

    async def event_generator():
        sub_queue, initial_status, existing_incidents = job.subscribe()
        try:
            yield f"event: status\ndata: {json.dumps(initial_status)}\n\n"
            for inc in existing_incidents:
                yield f"event: incident\ndata: {json.dumps(inc)}\n\n"

            if initial_status["state"] in TERMINAL_STATES:
                yield f"event: done\ndata: {json.dumps(initial_status)}\n\n"
                return

            while True:
                try:
                    event_name, event_payload = await asyncio.to_thread(sub_queue.get, True, 15.0)
                except queue.Empty:
                    current_status = job.to_status_dict()
                    if current_status["state"] in TERMINAL_STATES:
                        yield f"event: done\ndata: {json.dumps(current_status)}\n\n"
                        break
                    yield ": keepalive\n\n"
                    continue

                yield f"event: {event_name}\ndata: {json.dumps(event_payload)}\n\n"
                if event_name == "done":
                    break
        finally:
            job.unsubscribe(sub_queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.delete("/api/scan/{job_id}")
def cancel_scan(job_id: str):
    with _jobs_lock:
        job = _jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job pemindaian tidak ditemukan.")
    job.cancel_event.set()
    return {"jobId": job_id, "state": "cancelling"}


@app.get("/snapshots/{file_path:path}")
def serve_snapshot(file_path: str):
    snapshots_root = _get_snapshots_root()
    requested = os.path.abspath(os.path.join(snapshots_root, file_path))
    if os.path.commonpath([snapshots_root, requested]) != snapshots_root or not os.path.isfile(requested):
        raise HTTPException(status_code=404, detail="Snapshot tidak ditemukan.")
    return FileResponse(requested, media_type="image/jpeg")


def mount_frontend_if_built(target_app: FastAPI | None = None) -> bool:
    """Memasang berkas statis Next.js (web/out) di root '/' jika sudah di-build."""
    app_ref = target_app or app
    if not os.path.isdir(WEB_OUT_DIR):
        return False

    already_mounted = any(getattr(route, "name", None) == "web_frontend" for route in app_ref.routes)
    if not already_mounted:
        app_ref.mount("/", StaticFiles(directory=WEB_OUT_DIR, html=True), name="web_frontend")
    return True


mount_frontend_if_built(app)


def run_server(host: str = "127.0.0.1", port: int = 8000) -> None:
    """Menjalankan server lokal FastAPI untuk dashboard web i-see-u."""
    mount_frontend_if_built(app)
    print(f"[INFO] Menjalankan server lokal i-see-u di http://{host}:{port}")
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    run_server()
