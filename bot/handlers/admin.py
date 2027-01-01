"""Protected BullVanta administrator tools."""
import asyncio

from telegram import Update
from telegram.ext import ContextTypes

from bot.config import get_settings
from database.repository import admin_overview, admin_list_users, admin_recent_trades


def is_admin(user) -> bool:
    return bool(user and user.id in get_settings().admin_ids)


async def _deny(message) -> bool:
    await message.reply_text("⛔ This command is restricted to BullVanta administrators.")
    return False


async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user, message = update.effective_user, update.effective_message
    if not user or not message:
        return
    if not is_admin(user):
        await _deny(message)
        return
    try:
        data = await asyncio.to_thread(admin_overview)
        await message.reply_text(
            "🐂 BULLVANTA ADMIN DASHBOARD\n\n"
            f"Registered profiles: {data['profiles']}\n"
            f"Recorded trades: {data['trades']}\n"
            f"Open trades: {data['open_trades']}\n"
            f"Closed trades: {data['closed_trades']}\n\n"
            "Commands:\n/admin_users — latest registered users\n"
            "/admin_trades — latest recorded trades\n"
            "\nAdmin access is private. User trade details should be handled carefully."
        )
    except Exception:
        await message.reply_text("Admin dashboard could not load. Check the database connection.")


async def admin_users_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user, message = update.effective_user, update.effective_message
    if not user or not message:
        return
    if not is_admin(user):
        await _deny(message)
        return
    try:
        users = await asyncio.to_thread(admin_list_users, 20)
        if not users:
            await message.reply_text("No registered users found.")
            return
        lines = ["👥 LATEST BULLVANTA USERS"]
        for profile in users:
            name = profile.get("display_name") or "Trader"
            username = "@" + profile["username"] if profile.get("username") else "No username"
            lines.append(f"• {name} · {username} · Telegram ID {profile.get('telegram_user_id')}")
        await message.reply_text("\n".join(lines))
    except Exception:
        await message.reply_text("Could not load users. Check the database connection.")


async def admin_trades_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user, message = update.effective_user, update.effective_message
    if not user or not message:
        return
    if not is_admin(user):
        await _deny(message)
        return
    try:
        trades = await asyncio.to_thread(admin_recent_trades, 20)
        if not trades:
            await message.reply_text("No trades found.")
            return
        lines = ["📋 LATEST RECORDED TRADES"]
        for trade in trades:
            lines.append(
                f"• {trade.get('symbol')} · {str(trade.get('side', '')).upper()} · "
                f"{str(trade.get('status', '')).upper()} · Owner {trade.get('user_id')}"
            )
        await message.reply_text("\n".join(lines))
    except Exception:
        await message.reply_text("Could not load trades. Check the database connection.")
