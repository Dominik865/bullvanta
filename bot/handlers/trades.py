"""Trade entry, journal, close-trade and statistics Telegram workflows."""
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler
from pydantic import ValidationError
from trading.models import TradeInput
from database.repository import add_trade, list_trades, performance_summary, close_trade, update_trade_notes

SYMBOL, SIDE, ENTRY, QUANTITY, RISK = range(5)


def _money(value):
    return f"{Decimal(str(value)):.2f}"


async def add_trade_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["trade_draft"] = {}
    await update.effective_message.reply_text("➕ New trade\n\nEnter the symbol (example: XAUUSD or BTCUSDT).")
    return SYMBOL


async def symbol_step(update: Update, context: ContextTypes.DEFAULT_TYPE):
    symbol = update.effective_message.text.strip().upper()
    if not symbol or len(symbol) > 30:
        await update.effective_message.reply_text("Enter a valid symbol (1–30 characters).")
        return SYMBOL
    context.user_data["trade_draft"]["symbol"] = symbol
    await update.effective_message.reply_text("Choose the trade direction:", reply_markup=InlineKeyboardMarkup([
        [InlineKeyboardButton("🟢 LONG", callback_data="trade_side:long"), InlineKeyboardButton("🔴 SHORT", callback_data="trade_side:short")]
    ]))
    return SIDE


async def side_step(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    side = query.data.split(":", 1)[1]
    context.user_data["trade_draft"]["side"] = side
    await query.edit_message_text(f"Direction: {side.upper()}\nEnter your entry price.")
    return ENTRY


async def entry_step(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        value = Decimal(update.effective_message.text.strip())
        if not value.is_finite() or value <= 0: raise InvalidOperation
    except (InvalidOperation, ValueError):
        await update.effective_message.reply_text("Enter a valid price greater than zero.")
        return ENTRY
    context.user_data["trade_draft"]["entry_price"] = str(value)
    await update.effective_message.reply_text("Enter quantity / lot size (must be greater than zero).")
    return QUANTITY


async def quantity_step(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        value = Decimal(update.effective_message.text.strip())
        if not value.is_finite() or value <= 0: raise InvalidOperation
    except (InvalidOperation, ValueError):
        await update.effective_message.reply_text("Enter a valid quantity greater than zero.")
        return QUANTITY
    context.user_data["trade_draft"]["quantity"] = str(value)
    await update.effective_message.reply_text("Enter the money amount you risked (example: 25). Type 0 if you don't track risk.")
    return RISK


async def risk_step(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        risk = Decimal(update.effective_message.text.strip())
        if not risk.is_finite() or risk < 0: raise InvalidOperation
    except (InvalidOperation, ValueError):
        await update.effective_message.reply_text("Enter a valid risk amount, or 0 if unknown.")
        return RISK
    draft = dict(context.user_data.get("trade_draft", {}))
    draft.update({"risk_amount": str(risk) if risk > 0 else None,
                  "opened_at": datetime.now(timezone.utc), "notes": ""})
    try:
        validated = TradeInput.model_validate(draft)
        payload = validated.model_dump(mode="json", exclude={"exit_price", "closed_at"})
        payload["status"] = "open"
        saved = await __import__("asyncio").to_thread(add_trade, update.effective_user, payload)
        context.user_data.pop("trade_draft", None)
        await update.effective_message.reply_text(
            f"✅ Trade saved to your private journal.\n\n{saved['symbol']} · {saved['side'].upper()}\nEntry: {saved['entry_price']}\nQuantity: {saved['quantity']}\nStatus: OPEN",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("📒 View Journal", callback_data="journal")]]))
    except ValidationError as exc:
        await update.effective_message.reply_text("Trade details failed validation: " + exc.errors()[0]["msg"] + ". Please cancel and start again.")
    except Exception:
        await update.effective_message.reply_text("I couldn't save the trade. Check the database setup and try again.")
    return ConversationHandler.END


async def cancel_trade(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.pop("trade_draft", None)
    await update.effective_message.reply_text("Trade entry cancelled.")
    return ConversationHandler.END


async def show_journal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        trades = await __import__("asyncio").to_thread(list_trades, update.effective_user, 15)
        if not trades:
            message = "📒 Your journal is empty. Choose Add Trade to record your first trade."
        else:
            lines = ["📒 *YOUR RECENT TRADES*"]
            for t in trades:
                lines.append(f"• {t['symbol']} · {t['side'].upper()} · {t['status'].upper()} · Entry {t['entry_price']}\n  ID: `{t['id']}`" )
            message = "\n".join(lines)
        await update.effective_message.reply_text(message, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("➕ Add Trade", callback_data="add_trade")],
            [InlineKeyboardButton("📊 Statistics", callback_data="statistics")]
        ]))
    except Exception:
        await update.effective_message.reply_text("I couldn't load your journal. Please check the database connection.")


async def show_statistics(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        s = await __import__("asyncio").to_thread(performance_summary, update.effective_user)
        await update.effective_message.reply_text(
            "📊 *YOUR PERFORMANCE*\n\n"
            f"Closed trades: {s['closed']}\nOpen trades: {s['open']}\n"
            f"Wins: {s['wins']} · Losses: {s['losses']}\nWin rate: {s['win_rate']:.1f}%\n"
            f"Realised gross P/L: {_money(s['total'])}\nTotal R: {s['total_r']:.2f}R\n\n"
            "_P/L excludes fees, swaps and commissions. Make sure quantity matches the instrument's contract units._",
            parse_mode="Markdown")
    except Exception:
        await update.effective_message.reply_text("I couldn't calculate your statistics. Please check the database connection.")


async def close_trade_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.callback_query:
        await update.callback_query.answer()
    try:
        trades = await __import__("asyncio").to_thread(list_trades, update.effective_user, 30)
        opened = [t for t in trades if t.get("status") == "open"]
        if not opened:
            await update.effective_message.reply_text("You have no open trades to close.")
            return ConversationHandler.END
        rows = [[InlineKeyboardButton(f"{t['symbol']} · {t['side'].upper()} · {t['entry_price']}", callback_data=f"close_pick:{t['id']}")] for t in opened]
        await update.effective_message.reply_text("Select the open trade to close:", reply_markup=InlineKeyboardMarkup(rows))
    except Exception:
        await update.effective_message.reply_text("I couldn't load your open trades.")
    return 10


async def close_pick(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    trade_id = query.data.split(":", 1)[1]
    context.user_data["closing_trade_id"] = trade_id
    await query.edit_message_text("Enter the exit price for this trade.")
    return 11


async def close_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        price = Decimal(update.effective_message.text.strip())
        if not price.is_finite() or price <= 0: raise InvalidOperation
        result = await __import__("asyncio").to_thread(close_trade, update.effective_user, context.user_data.pop("closing_trade_id"), price)
        await update.effective_message.reply_text(f"✅ Trade closed.\n{result['symbol']}\nGross P/L: {_money(result['pnl'])}\nR: {result.get('r_multiple') or 'Not available'}")
    except (InvalidOperation, ValueError):
        await update.effective_message.reply_text("Enter a valid exit price greater than zero.")
        return 11
    except Exception:
        await update.effective_message.reply_text("I couldn't close that trade.")
    return ConversationHandler.END


async def note_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Usage: /note TRADE_UUID your note text"""
    if not update.effective_message:
        return
    args = context.args or []
    if len(args) < 2:
        await update.effective_message.reply_text("Usage: /note TRADE_UUID your note text\nCopy the full trade ID from your journal.")
        return
    trade_id, notes = args[0], " ".join(args[1:])
    try:
        saved = await __import__("asyncio").to_thread(update_trade_notes, update.effective_user, trade_id, notes)
        await update.effective_message.reply_text(f"✅ Notes updated for {saved['symbol']}.")
    except ValueError as exc:
        await update.effective_message.reply_text(str(exc))
    except Exception:
        await update.effective_message.reply_text("I couldn't update those notes. Please check the database connection.")
