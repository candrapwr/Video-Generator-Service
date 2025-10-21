import shutil
import uuid
from pathlib import Path
from typing import List, Optional

from fastapi import (
    BackgroundTasks,
    FastAPI,
    File,
    Form,
    HTTPException,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from make_video import create_video

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "outputs"
JOB_DIR = BASE_DIR / "jobs_tmp"
STATIC_DIR = BASE_DIR / "static"

OUTPUT_DIR.mkdir(exist_ok=True)
JOB_DIR.mkdir(exist_ok=True)
STATIC_DIR.mkdir(exist_ok=True)

ALLOWED_MEDIA_EXT = {".png", ".jpg", ".jpeg", ".mp4", ".mov", ".avi", ".mkv", ".webm"}
ALLOWED_AUDIO_EXT = {".mp3"}

app = FastAPI(
    title="Video Generator API",
    version="1.0.0",
    description="REST API untuk membuat video dari gambar/video dengan audio latar.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

jobs_state = {}


def parse_resolution(resolution: Optional[str]) -> Optional[tuple[int, int]]:
    if not resolution:
        return None
    try:
        width, height = map(int, resolution.lower().split("x"))
        if width <= 0 or height <= 0:
            raise ValueError
        return width, height
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Format resolusi harus WIDTHxHEIGHT (contoh: 1280x720)") from exc


def save_upload(upload: UploadFile, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("wb") as buffer:
        shutil.copyfileobj(upload.file, buffer)
    upload.file.close()


def process_job(
    job_id: str,
    media_folder: Path,
    audio_path: Path,
    output_path: Path,
    fps: int,
    resolution: Optional[tuple[int, int]],
    no_zoom: bool,
) -> None:
    jobs_state[job_id]["status"] = "processing"
    try:
        create_video(str(media_folder), str(audio_path), str(output_path), fps=fps, resolution=resolution, no_zoom=no_zoom)
        jobs_state[job_id]["status"] = "completed"
        jobs_state[job_id]["download_url"] = f"/download/{output_path.name}"
    except Exception as exc:  # noqa: BLE001
        jobs_state[job_id]["status"] = "failed"
        jobs_state[job_id]["message"] = str(exc)
    finally:
        shutil.rmtree(media_folder.parent, ignore_errors=True)


@app.get("/", response_class=FileResponse)
def read_root() -> Path:
    return STATIC_DIR / "index.html"


@app.post("/generate")
async def generate_video(
    background_tasks: BackgroundTasks,
    media_files: List[UploadFile] = File(..., description="Minimal satu file gambar/video"),
    audio_file: UploadFile = File(..., description="File audio MP3"),
    fps: int = Form(24, ge=10, le=60),
    resolution: Optional[str] = Form(None),
    no_zoom: bool = Form(False),
):
    if not media_files:
        raise HTTPException(status_code=400, detail="Minimal satu file media diperlukan.")

    audio_suffix = Path(audio_file.filename or "").suffix.lower()
    if audio_suffix not in ALLOWED_AUDIO_EXT:
        raise HTTPException(status_code=400, detail="Audio harus berformat MP3.")

    res_tuple = parse_resolution(resolution)

    job_id = uuid.uuid4().hex
    work_dir = JOB_DIR / job_id
    media_dir = work_dir / "media"
    work_dir.mkdir(parents=True, exist_ok=False)
    media_dir.mkdir(parents=True, exist_ok=False)

    saved_any = False
    for index, upload in enumerate(media_files):
        suffix = Path(upload.filename or "").suffix.lower()
        if suffix not in ALLOWED_MEDIA_EXT:
            raise HTTPException(status_code=400, detail=f"Tipe file tidak didukung: {upload.filename}")
        target = media_dir / f"{index:03d}{suffix}"
        save_upload(upload, target)
        saved_any = True

    if not saved_any:
        raise HTTPException(status_code=400, detail="Tidak ada media valid yang diunggah.")

    audio_path = work_dir / f"audio{audio_suffix}"
    save_upload(audio_file, audio_path)

    output_filename = f"{uuid.uuid4().hex}.mp4"
    output_path = OUTPUT_DIR / output_filename

    jobs_state[job_id] = {
        "status": "queued",
        "message": "Menunggu giliran render.",
        "download_url": None,
    }

    background_tasks.add_task(
        process_job,
        job_id,
        media_dir,
        audio_path,
        output_path,
        fps,
        res_tuple,
        no_zoom,
    )

    return JSONResponse({"job_id": job_id, "status": "queued"})


@app.get("/status/{job_id}")
def get_status(job_id: str):
    job = jobs_state.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job tidak ditemukan.")
    return job


@app.get("/download/{filename}")
def download_output(filename: str):
    target = OUTPUT_DIR / filename
    if not target.exists():
        raise HTTPException(status_code=404, detail="File tidak ditemukan.")
    return FileResponse(target, media_type="video/mp4", filename=filename)


@app.get("/jobs")
def list_jobs():
    return [{"job_id": key, **value} for key, value in jobs_state.items()]


def run():
    import uvicorn

    uvicorn.run(
        "api_server:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
        workers=1,
    )


if __name__ == "__main__":
    run()
