"""Telegram bot that converts formatted text into native quiz polls."""

from __future__ import annotations

import asyncio
import logging
import os

from telegram import BotCommand, Update
from telegram.error import RetryAfter, TelegramError
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from quiz_parser import Quiz, QuizFormatError, parse_quizzes


logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
LOGGER = logging.getLogger(__name__)

MAX_QUIZZES_PER_MESSAGE = 50
MAX_TEXT_FILE_BYTES = 250_000
SEND_DELAY_SECONDS = 0.8

FORMAT_EXAMPLE = """Send your quiz like this:

? What is the capital of England?
a) Paris
b) London
c) Rome
d) Madrid
answer: b

You can send several quizzes together. Start each new question with ?
You may also write javob: b or put + before the correct option."""


async def post_init(application: Application) -> None:
    await application.bot.set_my_commands(
        [
            BotCommand("start", "Start the quiz bot"),
            BotCommand("format", "Show the quiz format"),
            BotCommand("help", "Show help"),
        ]
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    del context
    if update.effective_message:
        await update.effective_message.reply_text(
            "👋 Send me quiz text and I will create Telegram quizzes in this chat.\n\n"
            + FORMAT_EXAMPLE
        )


async def show_format(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    del context
    if update.effective_message:
        await update.effective_message.reply_text(FORMAT_EXAMPLE)


async def _send_quiz(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    quiz: Quiz,
) -> None:
    if update.effective_chat is None:
        return

    arguments = {
        "chat_id": update.effective_chat.id,
        "question": quiz.question,
        "options": list(quiz.options),
        "type": "quiz",
        "correct_option_ids": list(quiz.correct_option_ids),
        "allows_multiple_answers": len(quiz.correct_option_ids) > 1,
        "is_anonymous": True,
    }
    if quiz.explanation:
        arguments["explanation"] = quiz.explanation

    try:
        await context.bot.send_poll(**arguments)
    except RetryAfter as error:
        await asyncio.sleep(float(error.retry_after) + 1)
        await context.bot.send_poll(**arguments)


async def publish_quizzes(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    text: str,
) -> None:
    message = update.effective_message
    if message is None:
        return

    try:
        quizzes = parse_quizzes(text)
    except QuizFormatError as error:
        await message.reply_text(f"❌ {error}\n\n{FORMAT_EXAMPLE}")
        return

    if len(quizzes) > MAX_QUIZZES_PER_MESSAGE:
        await message.reply_text(
            f"Please send no more than {MAX_QUIZZES_PER_MESSAGE} quizzes at once."
        )
        return

    await message.reply_text(f"⏳ Creating {len(quizzes)} quiz{'zes' if len(quizzes) != 1 else ''}…")

    sent = 0
    for quiz in quizzes:
        try:
            await _send_quiz(update, context, quiz)
            sent += 1
        except TelegramError:
            LOGGER.exception("Telegram rejected a quiz poll")
            break
        if sent < len(quizzes):
            await asyncio.sleep(SEND_DELAY_SECONDS)

    if sent == len(quizzes):
        await message.reply_text(f"✅ {sent} quiz{'zes' if sent != 1 else ''} created.")
    else:
        await message.reply_text(
            f"⚠️ I created {sent} of {len(quizzes)} quizzes. Please check the last question and try again."
        )


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_message and update.effective_message.text:
        await publish_quizzes(update, context, update.effective_message.text)


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if message is None or message.document is None:
        return

    document = message.document
    file_name = (document.file_name or "").lower()
    if not file_name.endswith(".txt"):
        await message.reply_text("Please send a .txt file containing your quizzes.")
        return
    if document.file_size and document.file_size > MAX_TEXT_FILE_BYTES:
        await message.reply_text("The text file is too large. Please keep it under 250 KB.")
        return

    telegram_file = await document.get_file()
    data = await telegram_file.download_as_bytearray()
    try:
        text = bytes(data).decode("utf-8-sig")
    except UnicodeDecodeError:
        await message.reply_text("Please save the text file as UTF-8 and send it again.")
        return
    await publish_quizzes(update, context, text)


async def log_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    LOGGER.error("Unhandled update error for %r", update, exc_info=context.error)


def main() -> None:
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("BOT_TOKEN is missing. Add it as a Railway variable.")

    application = Application.builder().token(token).post_init(post_init).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("format", show_format))
    application.add_handler(CommandHandler("help", show_format))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    application.add_handler(MessageHandler(filters.Document.ALL, handle_document))
    application.add_error_handler(log_error)
    application.run_polling(drop_pending_updates=False)


if __name__ == "__main__":
    main()
