"""Extrae fotogramas y audio de un video con ffmpeg."""
from __future__ import annotations

import subprocess

from app.whatsapp.client import MediaUnavailable
import tempfile
from pathlib import Path

MAX_BYTES = 100 * 1024 * 1024
MAX_SECONDS = 180


class MediaTooLarge(Exception):
    """Video demasiado pesado o largo para analizarlo."""


def _duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", str(path)], capture_output=True, text=True, check=True)
    return float(out.stdout.strip() or 0)


def extract_video(data: bytes, max_frames: int = 4, max_seconds: int = MAX_SECONDS) -> tuple[list[bytes], bytes | None]:
    try:
        return _extract(data, max_frames, max_seconds)
    except (subprocess.CalledProcessError, ValueError) as exc:
        raise MediaUnavailable(f"video ilegible: {exc}") from exc


def _extract(data: bytes, max_frames: int, max_seconds: int) -> tuple[list[bytes], bytes | None]:
    if len(data) > MAX_BYTES:
        raise MediaTooLarge("más de 100 MB")
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "in"
        src.write_bytes(data)
        dur = _duration(src)
        if dur > max_seconds:
            raise MediaTooLarge(f"{dur:.0f} s")
        if dur <= 0:
            raise ValueError("duración desconocida")
        frames = []
        for i in range(max_frames):
            t = dur * (i + 0.5) / max_frames
            out = Path(d) / f"f{i}.jpg"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{t:.2f}", "-i", str(src),
                            "-frames:v", "1", "-vf", "scale='min(1024,iw)':-2", str(out)], check=True)
            if out.exists():
                frames.append(out.read_bytes())
        audio_path = Path(d) / "a.ogg"
        r = subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-vn",
                            "-c:a", "libopus", "-b:a", "32k", str(audio_path)], capture_output=True)
        audio = audio_path.read_bytes() if r.returncode == 0 and audio_path.exists() and audio_path.stat().st_size else None
        return frames, audio
