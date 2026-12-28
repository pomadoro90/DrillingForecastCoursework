# -*- coding: utf-8 -*-
"""Assemble the demo video from CDP screencast frames and per-scene narration.

Inputs:
  demo/timeline.json   — scene start/end and frame timestamps from record_demo.js
  demo/audio/*.wav     — neural voice-over per scene (demo_scenes.py)
  frames dir           — JPEG frames (default: %TEMP%/opencode/demo_frames)

Output:
  demo/DrillingForecast_demo.mp4  (1920x1080, H.264 + AAC)
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

import imageio_ffmpeg

HERE = Path(__file__).resolve().parent
TIMELINE = json.loads((HERE / "timeline.json").read_text(encoding="utf-8"))
FRAMES_DIR = Path(os.environ.get("DEMO_FRAMES_DIR", str(Path(tempfile.gettempdir()) / "drilling_demo_frames")))
WORK = Path(os.environ.get("DEMO_WORK_DIR", str(Path(tempfile.gettempdir()) / "drilling_demo_build")))
WORK.mkdir(exist_ok=True)
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
OUT = HERE / "DrillingForecast_demo.mp4"
POSTER = HERE / "demo_poster.jpg"

SR = 48000
CH = 2
SAMPWIDTH = 2


def build_audio(total: float) -> Path:
    n_total = int(round(total * SR))
    buf = bytearray(n_total * CH * SAMPWIDTH)  # silence
    for sc in TIMELINE["scenes"]:
        wav = HERE / "audio" / f"{sc['id']}.wav"
        if not wav.exists():
            print("no audio for", sc["id"])
            continue
        with wave.open(str(wav), "rb") as w:
            assert w.getframerate() == SR and w.getnchannels() == CH and w.getsampwidth() == SAMPWIDTH
            data = w.readframes(w.getnframes())
            frames = w.getnframes()
        start_frame = int(round(sc["start"] * SR))
        max_frames = max(0, n_total - start_frame)
        if frames > max_frames:
            data = data[: max_frames * CH * SAMPWIDTH]
            frames = max_frames
        off = start_frame * CH * SAMPWIDTH
        buf[off: off + len(data)] = data
        print(f"audio {sc['id']}: start={sc['start']:.2f}s dur={frames / SR:.2f}s")
    out_wav = WORK / "narration.wav"
    with wave.open(str(out_wav), "wb") as w:
        w.setnchannels(CH); w.setsampwidth(SAMPWIDTH); w.setframerate(SR)
        w.writeframes(bytes(buf))
    return out_wav


def build_concat_list() -> Path:
    frames = TIMELINE["frames"]
    end = TIMELINE["recording_end"]
    lines: list[str] = []
    for i, fr in enumerate(frames):
        nxt = frames[i + 1]["ts"] if i + 1 < len(frames) else end
        dur = max(0.001, nxt - fr["ts"])
        p = (FRAMES_DIR / fr["file"]).as_posix()
        lines.append(f"file '{p}'")
        lines.append(f"duration {dur:.4f}")
    # concat demuxer requires repeating the last file
    lines.append(f"file '{(FRAMES_DIR / frames[-1]['file']).as_posix()}'")
    out = WORK / "frames.txt"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def main() -> None:
    end = float(TIMELINE["recording_end"])
    print("total duration:", end, "frames:", len(TIMELINE["frames"]))
    wav = build_audio(end)
    flist = build_concat_list()
    silent = WORK / "video_silent.mp4"
    cmd = [
        FFMPEG, "-y", "-loglevel", "warning", "-f", "concat", "-safe", "0", "-i", str(flist),
        "-vf", "fps=30,scale=1920:1080:in_range=full:out_range=tv,format=yuv420p", "-r", "30",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-movflags", "+faststart", str(silent),
    ]
    subprocess.run(cmd, check=True)
    cmd2 = [
        FFMPEG, "-y", "-loglevel", "warning", "-i", str(silent), "-i", str(wav),
        "-c:v", "copy", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
        "-shortest", "-movflags", "+faststart", str(OUT),
    ]
    subprocess.run(cmd2, check=True)
    # poster from a representative overview frame
    sc = next(s for s in TIMELINE["scenes"] if s["id"] == "02_overview")
    t = sc["start"] + 3.5
    best = None
    for fr in TIMELINE["frames"]:
        if fr["ts"] <= t:
            best = fr
        else:
            break
    if best:
        shutil.copyfile(FRAMES_DIR / best["file"], POSTER)
    print("saved", OUT, f"{OUT.stat().st_size / 1024 / 1024:.1f} MB")
    # print duration from ffmpeg stderr (no ffprobe needed)
    r = subprocess.run([FFMPEG, "-i", str(OUT)], capture_output=True, text=True, encoding="utf-8", errors="ignore")
    for line in (r.stderr or "").splitlines():
        if "Duration" in line or "Stream" in line:
            print(" ", line.strip())


if __name__ == "__main__":
    main()
