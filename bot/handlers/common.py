from __future__ import annotations

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

router = Router(name="common")

WELCOME = (
    "<b>Привет!</b> Я делаю видеокружки из обычных видео.\n\n"
    "Пришли видео или GIF — верну аккуратный кружок 640×640, до 60 секунд.\n"
    "Или ответь на видео командой <code>/circle</code>."
)

HELP = (
    "<b>Как пользоваться</b>\n\n"
    "🎥 Отправь видео, GIF или видео-файл — я сделаю из него кружок.\n"
    "🎥 Либо ответь на видео командой <code>/circle</code>.\n\n"
    "⚙️ <b>Ограничения:</b>\n"
    "• видео до 20 МБ — лимит Bot API на скачивание файлов ботами;\n"
    "• кружок — до 60 секунд и всегда 640×640;\n"
    "• если видео длиннее 60 секунд, возьму первые 60.\n\n"
    "Команды: /start, /circle, /help"
)


def main_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="ℹ️ Помощь", callback_data="help")]]
    )


async def safe_edit(
    message: Message,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> None:
    try:
        await message.edit_text(text, reply_markup=reply_markup)
    except TelegramBadRequest:
        await message.answer(text, reply_markup=reply_markup)


@router.message(Command("start"))
async def start(message: Message) -> None:
    await message.answer(WELCOME, reply_markup=main_keyboard())


@router.message(Command("help"))
async def help_command(message: Message) -> None:
    await message.answer(HELP, reply_markup=main_keyboard())


@router.callback_query(F.data == "help")
async def help_callback(callback: CallbackQuery) -> None:
    if callback.message:
        await safe_edit(callback.message, HELP, main_keyboard())
    await callback.answer()


@router.callback_query(F.data == "menu")
async def menu_callback(callback: CallbackQuery) -> None:
    if callback.message:
        await safe_edit(callback.message, WELCOME, main_keyboard())
    await callback.answer()
