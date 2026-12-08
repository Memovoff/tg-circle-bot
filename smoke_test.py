"""Смоук-тест: проверяет ffmpeg/ffprobe и конвертацию в кружок без запуска бота.

Запуск:  python smoke_test.py
Нужны установленные ffmpeg/ffprobe (или FFMPEG_BIN/FFPROBE_BIN в .env).
"""

from __future__ import annotations

import asyncio
import os
import shutil
import tempfile
from pathlib import Path

from dotenv import load_dotenv

from bot.services.video import VideoTools


async def main() -> None:
    load_dotenv()
    video = VideoTools(
        os.getenv("FFMPEG_BIN", "ffmpeg"),
        os.getenv("FFPROBE_BIN", "ffprobe"),
    )
    workdir = Path(tempfile.mkdtemp(prefix="smoke-"))
    try:
        src = workdir / "source.mp4"
        print("[1/2] generate test video 1080x1920, 70s...")
        gen = await asyncio.create_subprocess_exec(
            video.ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "testsrc=size=1080x1920:rate=30:duration=70",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=70",
            "-shortest", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", str(src),
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE,
        )
        _, err = await gen.communicate()
        if gen.returncode != 0:
            raise RuntimeError(err.decode("utf-8", "replace")[-500:])

        duration = await video.duration(src)
        print(f"  source duration: {duration:.1f}s")

        print("[2/2] convert to video note...")
        out = await video.to_video_note(src, workdir / "note.mp4", size=640, max_seconds=60)
        info = await video._probe(out)  # noqa: SLF001 - internal call for the test
        stream = next(s for s in info["streams"] if s["codec_type"] == "video")
        print(
            f"  video note: {stream['width']}x{stream['height']}, "
            f"{float(info['format']['duration']):.1f}s, {out.stat().st_size / 1024:.0f} KB - ok"
        )
        if (stream["width"], stream["height"]) != (640, 640):
            raise RuntimeError("video note is not square")
        if float(info["format"]["duration"]) > 61:
            raise RuntimeError("video note is longer than 60 seconds")

        print("\nDONE")
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


if __name__ == "__main__":
    asyncio.run(main())
