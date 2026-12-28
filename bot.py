"""Minimal Telegram polling prototype for Voxcribe."""

import logging
import os

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters


logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Confirm that the bot is connected and ready."""
    if update.message is not None:
        await update.message.reply_text("Voxcribe подключён. Отправь текст или голосовое сообщение.")


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Acknowledge an ordinary text message without logging its contents."""
    if update.message is not None:
        await update.message.reply_text("Текстовое сообщение получено.")


async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Report safe voice metadata; downloading is intentionally a later step."""
    message = update.message
    if message is None or message.voice is None:
        return

    voice = message.voice
    logger.info(
        "Voice update received: update_id=%s message_id=%s duration=%s file_size=%s",
        update.update_id,
        message.message_id,
        voice.duration,
        voice.file_size,
    )
    await message.reply_text(
        "Голосовое сообщение получено. "
        f"Длительность: {voice.duration} сек."
    )


def main() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError("Не задана переменная окружения TELEGRAM_BOT_TOKEN")

    application = Application.builder().token(token).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.VOICE, handle_voice))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    logger.info("Voxcribe Telegram prototype started; waiting for messages")
    application.run_polling(allowed_updates=["message"])


if __name__ == "__main__":
    main()
