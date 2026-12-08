from __future__ import annotations

import asyncio
import logging
import shutil
import tempfile
from pathlib import Path
from typing import Any

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.types import FSInputFile, Message

from bot.config import Config
from bot.services.video import FFmpegError, VideoTools

router = Router(name="video")
log = logging.getLogger(__name__)


def _find_media(message: Message) -> Any | None:
    if message.video:
        return message.video
    if message.animation:
        return message.animation
    if message.document and (message.document.mime_type or "").startswith("video/"):
        return message.document
    return None


async def _convert(
    message: Message,
    media: Any,
    bot: Bot,
    config: Config,
    video: VideoTools,
    jobs: asyncio.Semaphore,
) -> None:
    size_mb = (getattr(media, "file_size", None) or 0) / (1024 * 1024)
    if size_mb > config.max_input_mb:
        await message.reply(
            f"Файл слишком большой ({size_mb:.1f} МБ). "
            f"Telegram отдаёт ботам файлы только до {config.max_input_mb} МБ — "
            "пришли видео покороче или сожми его."
        )
        return

    status = await message.reply("⏳ Делаю кружок…")
    workdir = Path(tempfile.mkdtemp(prefix="circle-", dir=config.temp_dir))

    try:
        async with jobs:
            src = workdir / "input"
            try:
                await bot.download(media, destination=src, timeout=120)
            except TelegramBadRequest as exc:
                log.warning("Не удалось скачать файл: %s", exc)
                await message.reply(
                    "Не смог скачать файл 😔 Скорее всего, он больше лимита Bot API "
                    f"({config.max_input_mb} МБ)."
                )
                return

            duration = await video.duration(src)
            out = await video.to_video_note(
                src,
                workdir / "note.mp4",
                size=config.note_size,
                max_seconds=config.max_note_seconds,
                crf=config.note_crf,
                preset=config.note_preset,
                max_fps=config.note_max_fps,
            )

            note_duration = int(min(duration, config.max_note_seconds)) if duration else None
            await message.answer_video_note(
                FSInputFile(out, filename="note.mp4"),
                length=config.note_size,
                duration=note_duration,
                reply_to_message_id=message.message_id,
            )

        if duration and duration > config.max_note_seconds:
            await message.reply(
                f"Видео было {duration:.0f} с — Telegram разрешает кружки до "
                f"{config.max_note_seconds} с, поэтому взял начало."
            )
    except FFmpegError as exc:
        log.warning("ffmpeg не справился: %s", exc)
        await message.reply(
            "Не получилось сконвертировать 😔\n"
            "Попробуй обычный MP4 (H.264) или GIF. Если ошибка повторяется — "
            "проверь, что ffmpeg установлен и работает."
        )
    except TelegramBadRequest as exc:
        log.warning("Telegram отклонил кружок: %s", exc)
        await message.reply("Telegram не принял кружок. Попробуй другое видео.")
    finally:
        try:
            await status.delete()
        except TelegramBadRequest:
            pass
        shutil.rmtree(workdir, ignore_errors=True)


@router.message(F.video_note)
async def on_video_note(message: Message) -> None:
    await message.reply("Это уже кружок 🙂 Пришли обычное видео — сделаю из него кружок.")


@router.message(F.video | F.animation)
async def on_video(
    message: Message,
    bot: Bot,
    config: Config,
    video: VideoTools,
    jobs: asyncio.Semaphore,
) -> None:
    media = _find_media(message)
    if media is None:
        return
    await _convert(message, media, bot, config, video, jobs)


@router.message(F.document)
async def on_document(
    message: Message,
    bot: Bot,
    config: Config,
    video: VideoTools,
    jobs: asyncio.Semaphore,
) -> None:
    media = _find_media(message)
    if media is None:
        return  # не видео — молча игнорируем
    await _convert(message, media, bot, config, video, jobs)


@router.message(Command("circle"))
async def circle_command(
    message: Message,
    bot: Bot,
    config: Config,
    video: VideoTools,
    jobs: asyncio.Semaphore,
) -> None:
    target = message.reply_to_message
    media = _find_media(target) if target else None
    if target and target.video_note:
        await message.reply("Это уже кружок 🙂")
        return
    if media is None:
        await message.reply(
            "Пришли видео или ответь командой <code>/circle</code> на видео — "
            "и я сделаю кружок."
        )
        return
    await _convert(message, media, bot, config, video, jobs)
