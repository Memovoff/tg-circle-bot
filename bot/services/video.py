from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path

log = logging.getLogger(__name__)


class FFmpegError(RuntimeError):
    """Ошибка вызова ffmpeg/ffprobe."""


def _tail(raw: bytes, limit: int = 1200) -> str:
    return raw.decode("utf-8", "replace").strip()[-limit:]


class VideoTools:
    def __init__(self, ffmpeg: str = "ffmpeg", ffprobe: str = "ffprobe", timeout: float = 300.0) -> None:
        self.ffmpeg = ffmpeg
        self.ffprobe = ffprobe
        self.timeout = timeout

    async def duration(self, src: Path) -> float:
        try:
            data = await self._probe(src)
        except FFmpegError:
            # ffprobe может отсутствовать (например, на хостинге без ffmpeg):
            # длительность не критична, Telegram сам её посчитает
            return 0.0
        raw = (data.get("format") or {}).get("duration")
        if raw is None:
            for stream in data.get("streams") or []:
                if stream.get("duration"):
                    raw = stream["duration"]
                    break
        try:
            return float(raw)
        except (TypeError, ValueError):
            return 0.0

    async def to_video_note(
        self,
        src: Path,
        dst: Path,
        *,
        size: int = 640,
        max_seconds: int = 60,
        crf: int = 20,
        preset: str = "medium",
        max_fps: int = 60,
    ) -> Path:
        """Центрированный квадрат size×size, до max_seconds, H.264/AAC — формат кружка."""
        vf_parts = [
            f"scale={size}:{size}:force_original_aspect_ratio=increase",
            f"crop={size}:{size}",
        ]
        fps = await self._fps(src) if max_fps > 0 else 0.0
        if fps and fps > max_fps:
            vf_parts.append(f"fps={max_fps}")
        vf_parts.append("setsar=1")

        args = [
            self.ffmpeg,
            "-hide_banner",
            "-loglevel", "error",
            "-y",
            "-i", str(src),
            "-map", "0:v:0",
            "-map", "0:a:0?",
            "-t", str(max_seconds),
            "-vf", ",".join(vf_parts),
            "-c:v", "libx264",
            "-preset", preset,
            "-crf", str(crf),
            "-profile:v", "main",
            "-level", "4.0",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "128k",
            "-ac", "2",
            "-ar", "44100",
            "-movflags", "+faststart",
            str(dst),
        ]
        await self._run(args)
        if not dst.exists() or dst.stat().st_size == 0:
            raise FFmpegError("ffmpeg не создал выходной файл")
        return dst

    async def _fps(self, src: Path) -> float:
        try:
            data = await self._probe(src)
        except FFmpegError:
            return 0.0
        for stream in data.get("streams") or []:
            if stream.get("codec_type") != "video":
                continue
            raw = stream.get("avg_frame_rate") or stream.get("r_frame_rate") or "0/1"
            num, _, den = str(raw).partition("/")
            try:
                return float(num) / float(den or 1)
            except (TypeError, ValueError, ZeroDivisionError):
                return 0.0
        return 0.0

    async def _probe(self, src: Path) -> dict:
        try:
            proc = await asyncio.create_subprocess_exec(
                self.ffprobe,
                "-v", "error",
                "-print_format", "json",
                "-show_format",
                "-show_streams",
                str(src),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except FileNotFoundError as exc:
            raise FFmpegError(
                f"{self.ffprobe} не найден. Установи ffmpeg или укажи FFPROBE_BIN в .env"
            ) from exc

        out, err = await proc.communicate()
        if proc.returncode != 0:
            raise FFmpegError(f"ffprobe: {_tail(err)}")
        try:
            return json.loads(out.decode("utf-8", "replace") or "{}")
        except json.JSONDecodeError as exc:
            raise FFmpegError("ffprobe вернул некорректный JSON") from exc

    async def _run(self, args: list[str]) -> None:
        try:
            proc = await asyncio.create_subprocess_exec(
                *args,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE,
            )
        except FileNotFoundError as exc:
            raise FFmpegError(
                f"{args[0]} не найден. Установи ffmpeg или укажи FFMPEG_BIN в .env"
            ) from exc

        try:
            _, err = await asyncio.wait_for(proc.communicate(), timeout=self.timeout)
        except asyncio.TimeoutError as exc:
            proc.kill()
            await proc.wait()
            raise FFmpegError(f"ffmpeg не уложился в {self.timeout:.0f} с") from exc

        if proc.returncode != 0:
            raise FFmpegError(_tail(err))
