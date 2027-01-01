"""Public entry points and navigation callbacks."""
import asyncio

from telegram import Update
from telegram.ext import ContextTypes

from bot.keyboards import main_menu
from bot.handlers.trades import show_journal, show_statistics, calendar_command
from database.repository import ensure_profile

WELCOME = (
    "🐂 WELCOME TO BULLVANTA 2.0\\n\\n"
    "Your trading workspace for disciplined trade tracking.\\n\\n"
    "Choose an option below to get started."
)

HELP_TEXT = """BULLVANTA HELP

/start — Open the main menu
/help — Show this help
/id — Show your Telegram numeric ID
/cancel — Cancel an active entry
/note TRADE_UUID text — Add or update trade notes
/export — Download your private trade history as CSV
/calendar — Show this month's trading activity
/calendar YYYY-MM — Show a selected month
/admin — Open protected admin tools
/admin_users — List latest users (admin only)
/admin_trades — List latest trades (admin only)

Never send passwords, API secrets or exchange keys to the bot."""


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if user:
        try:
            await asyncio.to_thread(ensure_profile, user)
        except Exception:
            # Navigation remains available while database setup is incomplete.
            pass
    if update.effective_message:
        await update.effective_message.reply_text(WELCOME, reply_markup=main_menu())


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_message:
        await update.effective_message.reply_text(HELP_TEXT)


async def id_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if update.effective_message and user:
        await update.effective_message.reply_text(
            f"Your Telegram numeric ID: {user.id}"
        )


async def menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query:
        return
    await query.answer()

    if query.data == "journal":
        await show_journal(update, context)
    elif query.data in {"statistics", "dashboard"}:
        await show_statistics(update, context)
    elif query.data == "calendar":
        await calendar_command(update, context)
    elif query.data == "profile":
        try:
            profile = await asyncio.to_thread(ensure_profile, update.effective_user)
            name = profile.get("display_name") or "Trader"
            username = "@" + profile["username"] if profile.get("username") else "Not set"
            await query.edit_message_text(
                f"YOUR PROFILE\\n\\nName: {name}\\nUsername: {username}"
                "\\nAccount: Telegram connected\\nVisibility: Private by default",
                reply_markup=main_menu(),
            )
        except Exception:
            await query.edit_message_text(
                "I couldn't load your profile. Please check the database setup.",
                reply_markup=main_menu(),
            )
    elif query.data == "help":
        await query.edit_message_text(HELP_TEXT, reply_markup=main_menu())
    else:
        await query.edit_message_text(
            "Choose an option below.", reply_markup=main_menu()
        )
