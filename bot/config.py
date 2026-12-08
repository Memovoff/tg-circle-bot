from __future__ import annotations

import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _env(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).strip()


def _env_int(name: str, default: int) -> int:
    raw = _env(name, str(default))
    try:
        return int(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class Config:
    bot_token: str

    ffmpeg: str
    ffprobe: str
    temp_dir: Path

    max_jobs: int
    max_input_mb: int
    max_note_seconds: int
    note_size: int
    note_crf: int
    note_preset: str
    note_max_fps: int

    tg_proxy: str


def _resolve_ffmpeg(configured: str) -> str:
    """ffmpeg из PATH, из настроек или из пакета imageio-ffmpeg (для хостингов без apt)."""
    if configured != "ffmpeg":
        return configured
    if shutil.which(configured):
        return configured
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001 — пакет опционален
        return configured


def load_config() -> Config:
    token = _env("BOT_TOKEN")
    if not token or ":" not in token:
        raise SystemExit(
            "BOT_TOKEN не задан или выглядит некорректно.\n"
            "Скопируй .env.example в .env и вставь токен от @BotFather."
        )

    temp_dir = Path(_env("TEMP_DIR") or Path(tempfile.gettempdir()) / "tg-circle-bot")
    temp_dir.mkdir(parents=True, exist_ok=True)

    return Config(
        bot_token=token,
        ffmpeg=_resolve_ffmpeg(_env("FFMPEG_BIN", "ffmpeg")),
        ffprobe=_env("FFPROBE_BIN", "ffprobe"),
        temp_dir=temp_dir,
        max_jobs=max(1, _env_int("MAX_JOBS", 2)),
        max_input_mb=max(1, _env_int("MAX_INPUT_MB", 20)),
        max_note_seconds=min(60, max(1, _env_int("MAX_NOTE_SECONDS", 60))),
        note_size=min(640, max(240, _env_int("NOTE_SIZE", 640))),
        note_crf=min(30, max(14, _env_int("NOTE_CRF", 18))),
        note_preset=_env("NOTE_PRESET", "medium"),
        note_max_fps=min(60, max(0, _env_int("NOTE_MAX_FPS", 60))),
        tg_proxy=_env("TG_PROXY"),
    )
