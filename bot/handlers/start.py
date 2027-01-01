"""Public entry points and navigation callbacks."""
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from bot.keyboards import main_menu
from bot.handlers.trades import show_journal, show_statistics, calendar_command
from database.repository import ensure_profile

WELCOME = "🐂 *WELCOME TO BULLVANTA 2.0*\n\nYour trading workspace for disciplined trade tracking.\n\nChoose an option below to get started."
HELP_TEXT = """*BULLVANTA HELP*

/start — Open the main menu
/help — Show this help
/id — Show your Telegram numeric ID
/cancel — Cancel an active entry
/note TRADE_UUID text — Add or update trade notes
/export — Download your private trade history as CSV
/calendar — Show this month's trading activity
/calendar YYYY-MM — Show a selected month
/admin — Open protected admin tools\n/admin_users — List latest users (admin only)\n/admin_trades — List latest trades (admin only)

Never send passwords, API secrets or exchange keys to the bot."""


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if user:
        try:
            await asyncio.to_thread(ensure_profile, user)
        except Exception:
            # The user can still navigate; database-dependent actions will show an error.
            pass
    if update.effective_message:
        await update.effective_message.reply_text(WELCOME, reply_markup=main_menu(), parse_mode="Markdown")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_message:
        await update.effective_message.reply_text(HELP_TEXT, parse_mode="Markdown")


async def id_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if update.effective_message and user:
        await update.effective_message.reply_text(f"Your Telegram numeric ID: `{user.id}`", parse_mode="Markdown")


async def menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query:
        return
    await query.answer()
    if query.data == "journal":
        await show_journal(update, context)
    elif query.data == "statistics":
        await show_statistics(update, context)
    elif query.data == "dashboard":
        await show_statistics(update, context)
    elif query.data == "calendar":\n        await calendar_command(update, context)\n    elif query.data == "profile":
        try:
            profile = await asyncio.to_thread(ensure_profile, update.effective_user)
            name = profile.get("display_name") or "Trader"
            username = ("@" + profile["username"]) if profile.get("username") else "Not set"
            await query.edit_message_text(f"👤 *YOUR PROFILE*\n\nName: {name}\nUsername: {username}\nAccount: Telegram connected\nVisibility: Private by default",
                parse_mode="Markdown", reply_markup=main_menu())
        except Exception:
            await query.edit_message_text("I couldn't load your profile. Please check the database setup.", reply_markup=main_menu())
    elif query.data == "help":
        await query.edit_message_text(HELP_TEXT, reply_markup=main_menu(), parse_mode="Markdown")
    else:
        await query.edit_message_text("Choose an option below.", reply_markup=main_menu())
