import os, re, uuid, shutil, subprocess
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

BASE = Path(__file__).parent
WORK = BASE / "work"
WORK.mkdir(exist_ok=True)
app = FastAPI(title="ClipForge API")
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")

def run(cmd):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr[-2500:])
    return p.stdout

def duration(path):
    return float(run(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(path)]).strip())

def safe_name(s):
    return re.sub(r"[^a-zA-Z0-9_-]+", "_", s)[:40] or "clip"

@app.get("/", response_class=HTMLResponse)
def home():
    return (BASE / "static" / "index.html").read_text(encoding="utf-8")

@app.post("/api/process")
async def process(
    mode: str = Form(...),
    clip_seconds: int = Form(45),
    source_url: str = Form(""),
    video: Optional[UploadFile] = File(None),
):
    if mode not in ("fixed", "highlight"):
        raise HTTPException(400, "Mode tidak dikenal.")
    job = WORK / uuid.uuid4().hex
    job.mkdir()
    src = job / "source.mp4"
    try:
        if video and video.filename:
            with src.open("wb") as f:
                shutil.copyfileobj(video.file, f)
        elif source_url.strip():
            # yt-dlp only; source must be legally accessible and permit processing.
            run(["yt-dlp", "--no-playlist", "-f", "bv*+ba/b", "--merge-output-format", "mp4",
                 "-o", str(job / "download.%(ext)s"), source_url.strip()])
            candidates = [p for p in job.glob("download.*") if p.suffix.lower() in (".mp4",".mkv",".webm",".mov")]
            if not candidates:
                raise RuntimeError("Video tidak berhasil diunduh dari sumber tersebut.")
            src = candidates[0]
        else:
            raise HTTPException(400, "Tempel link atau pilih file video.")

        total = duration(src)
        windows = []
        if mode == "fixed":
            length = max(10, min(int(clip_seconds), 180))
            start = 0.0
            while start < total:
                end = min(total, start + length)
                if end - start >= 5:
                    windows.append((start, end))
                start += length
        else:
            try:
                from faster_whisper import WhisperModel
                model = WhisperModel("tiny", device="cpu", compute_type="int8")
                segments, _ = model.transcribe(str(src), vad_filter=True)
                speech = [(s.start, s.end, s.text.strip()) for s in segments if s.text.strip()]
                if not speech:
                    raise RuntimeError("Tidak ditemukan percakapan yang bisa dianalisis.")
                # Rank 45-second windows by speech density and simple emphasis cues.
                step, length = 15, min(60, max(30, int(clip_seconds)))
                candidates = []
                for start in range(0, max(1, int(total - length) + 1), step):
                    end = min(total, start + length)
                    words = " ".join(t for a,b,t in speech if b > start and a < end)
                    density = sum(max(0, min(b,end)-max(a,start)) for a,b,t in speech) / max(1, end-start)
                    cues = len(re.findall(r"\b(ternyata|penting|wow|akhirnya|rahasia|masalah|solusi|kenapa|bagaimana|berhasil|gagal)\b", words.lower()))
                    candidates.append((density + min(cues,5)*0.035, start, end))
                candidates.sort(reverse=True)
                chosen = []
                for score, start, end in candidates:
                    if all(abs(start-x[0]) > length*0.65 for x in chosen):
                        chosen.append((start,end))
                    if len(chosen) >= 5: break
                windows = sorted(chosen)
            except ImportError:
                raise RuntimeError("Mode AI membutuhkan faster-whisper. Jalankan pip install -r requirements.txt lalu coba lagi.")
        outputs = []
        for i,(start,end) in enumerate(windows,1):
            out = job / f"clip_{i:02d}.mp4"
            run(["ffmpeg","-y","-ss",str(start),"-i",str(src),"-t",str(end-start),
                 "-vf","scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
                 "-c:v","libx264","-preset","veryfast","-crf","23","-c:a","aac","-b:a","128k",
                 "-movflags","+faststart",str(out)])
            outputs.append({"name":out.name,"url":f"/api/file/{job.name}/{out.name}"})
        return {"clips":outputs, "duration_seconds":round(total), "message":f"{len(outputs)} klip selesai dibuat."}
    except HTTPException:
        shutil.rmtree(job, ignore_errors=True)
        raise
    except Exception as e:
        shutil.rmtree(job, ignore_errors=True)
        raise HTTPException(500, str(e))

@app.get("/api/file/{job_id}/{filename}")
def get_file(job_id: str, filename: str):
    path = (WORK / job_id / filename).resolve()
    if WORK.resolve() not in path.parents or not path.is_file():
        raise HTTPException(404, "File tidak ditemukan.")
    return FileResponse(path, media_type="video/mp4", filename=filename)
