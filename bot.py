"""Minimal Telegram polling prototype for Voxcribe using aiogram."""

import asyncio
import logging
import os

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import Message


logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("voxcribe")

dispatcher = Dispatcher()


@dispatcher.message(CommandStart())
async def handle_start(message: Message) -> None:
    """Confirm that the bot is connected and ready."""
    await message.answer(
        "Voxcribe подключён. Отправь текст или голосовое сообщение."
    )


@dispatcher.message(F.voice)
async def handle_voice(message: Message) -> None:
    """Acknowledge voice metadata; downloading is intentionally a later step."""
    voice = message.voice
    if voice is None:
        return

    logger.info(
        "Voice message received: message_id=%s duration_seconds=%s file_size=%s",
        message.message_id,
        voice.duration,
        voice.file_size,
    )
    await message.answer(
        "Голосовое сообщение получено. "
        f"Длительность: {voice.duration} сек."
    )


@dispatcher.message(F.text)
async def handle_text(message: Message) -> None:
    """Acknowledge an ordinary text message without logging its contents."""
    await message.answer("Текстовое сообщение получено.")


async def main() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError("Не задана переменная окружения TELEGRAM_BOT_TOKEN")

    bot = Bot(token=token)
    logger.info("Voxcribe Telegram prototype started; waiting for messages")
    await dispatcher.start_polling(bot, allowed_updates=["message"])


if __name__ == "__main__":
    asyncio.run(main())
