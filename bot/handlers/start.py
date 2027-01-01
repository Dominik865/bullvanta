"""Public entry points and navigation callbacks."""
from telegram import Update
from telegram.ext import ContextTypes
from bot.keyboards import main_menu

WELCOME = "🐂 *WELCOME TO BULLVANTA 2.0*\n\nYour trading journal starts here.\n\nUse the menu to explore your workspace. Trade recording and analytics are being built in stages."
HELP_TEXT = "*BULLVANTA HELP*\n\n/start — Open the main menu\n/help — Show this help\n/id — Show your Telegram numeric ID\n\nNever send your passwords, API secrets or exchange keys to the bot."


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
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
    labels = {
        "dashboard": "📊 Dashboard\n\nYour performance dashboard will appear here after trade records are implemented.",
        "add_trade": "➕ Add Trade\n\nTrade entry is coming in the next build stage.",
        "journal": "📒 Journal\n\nYour private trading journal is coming in the next build stage.",
        "statistics": "📈 Statistics\n\nPerformance analytics will be connected after trade records are implemented.",
        "profile": "👤 Profile\n\nTrader profiles are coming in a later stage.",
        "help": HELP_TEXT,
    }
    await query.edit_message_text(labels.get(query.data, "Unknown menu item."), reply_markup=main_menu(), parse_mode="Markdown")
