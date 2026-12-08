from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from aiogram.types import BotCommand

from bot.config import load_config
from bot.handlers import common, video
from bot.services.video import VideoTools


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
    )
    log = logging.getLogger("bot")

    config = load_config()
    log.info("Запуск. Кружки: %d×%d, до %d с", config.note_size, config.note_size, config.max_note_seconds)

    bot = Bot(
        config.bot_token,
        session=AiohttpSession(proxy=config.tg_proxy) if config.tg_proxy else None,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Начать"),
            BotCommand(command="circle", description="Кружок из видео (ответом)"),
            BotCommand(command="help", description="Помощь"),
        ]
    )

    dp = Dispatcher()
    dp["config"] = config
    dp["video"] = VideoTools(config.ffmpeg, config.ffprobe)
    dp["jobs"] = asyncio.Semaphore(config.max_jobs)
    dp.include_routers(common.router, video.router)

    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await bot.session.close()


def run() -> None:
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass


if __name__ == "__main__":
    run()
