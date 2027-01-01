"""Telegram navigation keyboards."""
from telegram import InlineKeyboardButton, InlineKeyboardMarkup


def main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 Dashboard", callback_data="dashboard"), InlineKeyboardButton("➕ Add Trade", callback_data="add_trade")],
        [InlineKeyboardButton("📒 Journal", callback_data="journal"), InlineKeyboardButton("📈 Statistics", callback_data="statistics")],
        [InlineKeyboardButton("🔒 Close Trade", callback_data="close_trade"), InlineKeyboardButton("📅 Calendar", callback_data="calendar")],
        [InlineKeyboardButton("👤 Profile", callback_data="profile"), InlineKeyboardButton("❓ Help", callback_data="help")],
    ])
