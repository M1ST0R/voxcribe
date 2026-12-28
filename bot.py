"""Minimal Telegram polling prototype for Voxcribe using aiogram."""

import asyncio
import logging
import os
import tempfile
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import CommandStart
from aiogram.types import Message, Voice


MAX_VOICE_FILE_SIZE = 20 * 1024 * 1024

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


async def download_voice_file(bot: Bot, voice: Voice) -> int:
    """Download a Telegram voice note temporarily and validate the result."""
    if voice.file_size is not None and voice.file_size > MAX_VOICE_FILE_SIZE:
        raise ValueError("Голосовое сообщение превышает лимит скачивания Telegram")

    telegram_file = await bot.get_file(voice.file_id)
    if telegram_file.file_path is None:
        raise OSError("Telegram не вернул путь к голосовому файлу")

    if (
        telegram_file.file_size is not None
        and telegram_file.file_size > MAX_VOICE_FILE_SIZE
    ):
        raise ValueError("Голосовое сообщение превышает лимит скачивания Telegram")

    with tempfile.TemporaryDirectory(prefix="voxcribe-") as temporary_dir:
        audio_path = Path(temporary_dir) / "voice.ogg"
        await bot.download_file(telegram_file.file_path, destination=audio_path)

        if not audio_path.is_file():
            raise OSError("Telegram не создал локальный файл")

        actual_size = audio_path.stat().st_size
        if actual_size == 0:
            raise OSError("Скачанный файл пустой")
        if actual_size > MAX_VOICE_FILE_SIZE:
            raise ValueError("Скачанный файл превышает лимит Telegram")

        for expected_size in (voice.file_size, telegram_file.file_size):
            if expected_size is not None and actual_size != expected_size:
                raise OSError("Размер скачанного файла не совпадает с размером Telegram")

        with audio_path.open("rb") as audio_file:
            if audio_file.read(4) != b"OggS":
                raise ValueError("Файл не является контейнером OGG")

    # TemporaryDirectory удаляет каталог при выходе из with, включая выход по ошибке.
    return actual_size


@dispatcher.message(F.voice)
async def handle_voice(message: Message, bot: Bot) -> None:
    """Download, validate, and immediately clean up a voice note."""
    voice = message.voice
    if voice is None:
        return

    try:
        downloaded_size = await download_voice_file(bot, voice)
    except (TelegramAPIError, OSError, ValueError) as error:
        logger.warning(
            "Voice download failed: message_id=%s error_type=%s",
            message.message_id,
            type(error).__name__,
        )
        await message.answer(
            "Не удалось скачать или проверить голосовое сообщение. "
            "Попробуй отправить его ещё раз."
        )
        return

    logger.info(
        "Voice downloaded and validated: message_id=%s duration_seconds=%s size_bytes=%s",
        message.message_id,
        voice.duration,
        downloaded_size,
    )
    await message.answer(
        "Голосовое сообщение скачано и проверено "
        f"({downloaded_size} байт). Временный файл удалён."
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
