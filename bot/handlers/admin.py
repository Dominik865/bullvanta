"""Protected administrator entry point."""
from telegram import Update
from telegram.ext import ContextTypes
from bot.config import get_settings


async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    message = update.effective_message
    if not user or not message:
        return
    if user.id not in get_settings().admin_ids:
        await message.reply_text("⛔ This command is restricted to BullVanta administrators.")
        return
    await message.reply_text(
        "🐂 BULLVANTA ADMIN\n\n"
        "Access check: passed.\n"
        "Current stage: foundation.\n\n"
        "Admin dashboard, user moderation, reports and broadcast tools are not enabled yet."
    )
