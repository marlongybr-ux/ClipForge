# ClipForge — Android-ready AI Video Clipper (MVP)

This is an installable web app (PWA) designed for Android Chrome. It accepts a video URL or an uploaded video and creates:
- Fixed-length clips (for example 30 or 60 seconds)
- Automatic highlight clips using Whisper transcription + a simple speech/highlight scoring pass

## Important
This is source code, not a signed APK. To use URL processing, deploy the included backend to a server with FFmpeg installed. A public URL is only processed when the source permits downloading/processing and the server can access it. Do not use private, paywalled, DRM-protected, or unauthorized content.

## Run locally
1. Install Python 3.10+ and FFmpeg.
2. `pip install -r requirements.txt`
3. `uvicorn main:app --host 0.0.0.0 --port 8000`
4. Open `http://localhost:8000` on the same network, or deploy the server with HTTPS.
5. On Android Chrome, open the deployed URL, menu ⋮ → **Add to Home screen** / **Install app**.

For production, put the app behind HTTPS, add authentication, rate limits, storage cleanup, and a job queue. Do not expose an unauthenticated video downloader publicly.

## Modes
- **Durasi tetap**: splits the source into consecutive clips of selected length.
- **AI highlight**: transcribes audio with Whisper and ranks candidate windows using transcript cues. It is an MVP heuristic, not a guarantee of viral/high-quality selections.

## Supported sources
The backend uses yt-dlp. Availability depends on the source website, login requirements, geographic restrictions, and its terms. Uploading a local file is the most reliable option.
