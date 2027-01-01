"""Trade entry, journal, close-trade and statistics Telegram workflows."""
import asyncio
import csv
from io import StringIO, BytesIO
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from pydantic import ValidationError
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputFile
from telegram.ext import ContextTypes, ConversationHandler

from trading.models import TradeInput
from database.repository import (
    add_trade, list_trades, performance_summary, close_trade,
    update_trade_notes, delete_trade,
)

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
    await update.effective_message.reply_text(
        "Choose the trade direction:",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("🟢 LONG", callback_data="trade_side:long"),
            InlineKeyboardButton("🔴 SHORT", callback_data="trade_side:short"),
        ]]),
    )
    return SIDE


async def side_step(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["trade_draft"]["side"] = query.data.split(":", 1)[1]
    await query.edit_message_text(f"Direction: {context.user_data['trade_draft']['side'].upper()}\nEnter your entry price.")
    return ENTRY


async def entry_step(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        value = Decimal(update.effective_message.text.strip())
        if not value.is_finite() or value <= 0:
            raise InvalidOperation
    except (InvalidOperation, ValueError):
        await update.effective_message.reply_text("Enter a valid price greater than zero.")
        return ENTRY
    context.user_data["trade_draft"]["entry_price"] = str(value)
    await update.effective_message.reply_text("Enter quantity / lot size (must be greater than zero).")
    return QUANTITY


async def quantity_step(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        value = Decimal(update.effective_message.text.strip())
        if not value.is_finite() or value <= 0:
            raise InvalidOperation
    except (InvalidOperation, ValueError):
        await update.effective_message.reply_text("Enter a valid quantity greater than zero.")
        return QUANTITY
    context.user_data["trade_draft"]["quantity"] = str(value)
    await update.effective_message.reply_text("Enter the money amount you risked. Type 0 if unknown.")
    return RISK


async def risk_step(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        risk = Decimal(update.effective_message.text.strip())
        if not risk.is_finite() or risk < 0:
            raise InvalidOperation
    except (InvalidOperation, ValueError):
        await update.effective_message.reply_text("Enter a valid risk amount, or 0 if unknown.")
        return RISK
    draft = dict(context.user_data.get("trade_draft", {}))
    draft.update({
        "risk_amount": str(risk) if risk > 0 else None,
        "opened_at": datetime.now(timezone.utc), "notes": "",
    })
    try:
        validated = TradeInput.model_validate(draft)
        payload = validated.model_dump(mode="json", exclude={"exit_price", "closed_at"})
        payload["status"] = "open"
        saved = await asyncio.to_thread(add_trade, update.effective_user, payload)
        context.user_data.pop("trade_draft", None)
        await update.effective_message.reply_text(
            f"✅ Trade saved to your private journal.\n\n{saved['symbol']} · {saved['side'].upper()}\n"
            f"Entry: {saved['entry_price']}\nQuantity: {saved['quantity']}\nStatus: OPEN",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("📒 View Journal", callback_data="journal")
            ]]),
        )
    except ValidationError as exc:
        await update.effective_message.reply_text(
            "Trade details failed validation: " + exc.errors()[0]["msg"] + ". Please cancel and start again."
        )
    except Exception:
        await update.effective_message.reply_text("I couldn't save the trade. Check the database setup and try again.")
    return ConversationHandler.END


async def cancel_trade(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.pop("trade_draft", None)
    context.user_data.pop("closing_trade_id", None)
    await update.effective_message.reply_text("Action cancelled.")
    return ConversationHandler.END


async def show_journal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        trades = await asyncio.to_thread(list_trades, update.effective_user, 15)
        if not trades:
            message = "📒 Your journal is empty. Choose Add Trade to record your first trade."
        else:
            lines = ["📒 *YOUR RECENT TRADES*"]
            for t in trades:
                lines.append(
                    f"• {t['symbol']} · {t['side'].upper()} · {t['status'].upper()} · Entry {t['entry_price']}\n"
                    f"  ID: `{t['id']}`"
                )
            message = "\n".join(lines)
        await update.effective_message.reply_text(
            message, parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("➕ Add Trade", callback_data="add_trade")],
                [InlineKeyboardButton("🔒 Close Trade", callback_data="close_trade")],
                [InlineKeyboardButton("🗑 Delete Trade", callback_data="delete_trade")],
                [InlineKeyboardButton("📊 Statistics", callback_data="statistics")],
            ]),
        )
    except Exception:
        await update.effective_message.reply_text("I couldn't load your journal. Please check the database connection.")


async def show_statistics(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        s = await asyncio.to_thread(performance_summary, update.effective_user)
        factor = f"{s['profit_factor']:.2f}" if s["profit_factor"] is not None else "N/A"
        await update.effective_message.reply_text(
            "📊 *YOUR PERFORMANCE*\n\n"
            f"Closed trades: {s['closed']}\nOpen trades: {s['open']}\n"
            f"Wins: {s['wins']} · Losses: {s['losses']}\nWin rate: {s['win_rate']:.1f}%\n"
            f"Realised gross P/L: {_money(s['total'])}\nTotal R: {s['total_r']:.2f}R\n"
            f"Profit factor: {factor}\nExpectancy / trade: {_money(s['expectancy'])}\n"
            f"Average win: {_money(s['average_win'])} · Average loss: {_money(s['average_loss'])}\n"
            f"Max drawdown: {_money(s['max_drawdown'])}\n\n"
            "_P/L excludes fees, swaps and commissions. Drawdown is calculated chronologically from recorded closed-trade gross P/L; broker contract units are not yet modelled._",
            parse_mode="Markdown",
        )
    except Exception:
        await update.effective_message.reply_text("I couldn't calculate your statistics. Please check the database connection.")

async def close_trade_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.callback_query:
        await update.callback_query.answer()
    try:
        trades = await asyncio.to_thread(list_trades, update.effective_user, 30)
        opened = [t for t in trades if t.get("status") == "open"]
        if not opened:
            await update.effective_message.reply_text("You have no open trades to close.")
            return ConversationHandler.END
        rows = [[InlineKeyboardButton(
            f"{t['symbol']} · {t['side'].upper()} · {t['entry_price']}",
            callback_data=f"close_pick:{t['id']}",
        )] for t in opened]
        await update.effective_message.reply_text("Select the open trade to close:", reply_markup=InlineKeyboardMarkup(rows))
        return 10
    except Exception:
        await update.effective_message.reply_text("I couldn't load your open trades.")
        return ConversationHandler.END


async def close_pick(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["closing_trade_id"] = query.data.split(":", 1)[1]
    await query.edit_message_text("Enter the exit price for this trade.")
    return 11


async def close_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        price = Decimal(update.effective_message.text.strip())
        if not price.is_finite() or price <= 0:
            raise InvalidOperation
    except (InvalidOperation, ValueError):
        await update.effective_message.reply_text("Enter a valid exit price greater than zero.")
        return 11
    trade_id = context.user_data.get("closing_trade_id")
    if not trade_id:
        await update.effective_message.reply_text("No trade is selected. Start again from Close Trade.")
        return ConversationHandler.END
    try:
        result = await asyncio.to_thread(close_trade, update.effective_user, trade_id, price)
        context.user_data.pop("closing_trade_id", None)
        await update.effective_message.reply_text(
            f"✅ Trade closed.\n{result['symbol']}\nGross P/L: {_money(result['pnl'])}\n"
            f"R: {result.get('r_multiple') or 'Not available'}"
        )
    except ValueError as exc:
        await update.effective_message.reply_text(str(exc))
    except Exception:
        await update.effective_message.reply_text("I couldn't close that trade.")
    return ConversationHandler.END


async def delete_trade_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    try:
        trades = await asyncio.to_thread(list_trades, update.effective_user, 30)
        if not trades:
            await query.message.reply_text("Your journal is empty.")
            return
        rows = [[InlineKeyboardButton(
            f"{t['symbol']} · {t['side'].upper()} · {t['status'].upper()}",
            callback_data=f"delete_pick:{t['id']}",
        )] for t in trades]
        await query.message.reply_text("Select the trade to delete:", reply_markup=InlineKeyboardMarkup(rows))
    except Exception:
        await query.message.reply_text("I couldn't load your journal.")


async def delete_pick(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    trade_id = query.data.split(":", 1)[1]
    context.user_data["deleting_trade_id"] = trade_id
    await query.edit_message_text(
        "⚠️ Delete this trade permanently? This cannot be undone.",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("Confirm delete", callback_data="delete_confirm"),
            InlineKeyboardButton("Cancel", callback_data="delete_cancel"),
        ]]),
    )


async def delete_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    trade_id = context.user_data.pop("deleting_trade_id", None)
    if not trade_id:
        await query.edit_message_text("Deletion expired. Open your journal and try again.")
        return
    try:
        await asyncio.to_thread(delete_trade, update.effective_user, trade_id)
        await query.edit_message_text("🗑 Trade deleted from your private journal.")
    except ValueError as exc:
        await query.edit_message_text(str(exc))
    except Exception:
        await query.edit_message_text("I couldn't delete that trade. Please try again.")


async def delete_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data.pop("deleting_trade_id", None)
    await query.edit_message_text("Deletion cancelled.")


async def note_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.effective_message:
        return
    args = context.args or []
    if len(args) < 2:
        await update.effective_message.reply_text(
            "Usage: /note TRADE_UUID your note text\nCopy the full trade ID from your journal."
        )
        return
    trade_id, notes = args[0], " ".join(args[1:])
    try:
        saved = await asyncio.to_thread(update_trade_notes, update.effective_user, trade_id, notes)
        await update.effective_message.reply_text(f"✅ Notes updated for {saved['symbol']}.")
    except ValueError as exc:
        await update.effective_message.reply_text(str(exc))
    except Exception:
        await update.effective_message.reply_text("I couldn't update those notes. Please check the database connection.")



async def export_trades_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send the requesting user's trade history as a CSV file."""
    if not update.effective_message:
        return
    try:
        trades = await asyncio.to_thread(list_trades, update.effective_user, 1000)
        if not trades:
            await update.effective_message.reply_text("Your journal is empty. Add a trade before exporting.")
            return
        columns = [
            "id", "symbol", "side", "status", "entry_price", "exit_price",
            "quantity", "risk_amount", "pnl", "r_multiple", "opened_at",
            "closed_at", "notes",
        ]
        text_buffer = StringIO()
        writer = csv.DictWriter(text_buffer, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        # Prevent spreadsheet formula execution from user-controlled text fields.
        formula_fields = {"symbol", "side", "status", "notes"}
        for trade in trades:
            safe_trade = dict(trade)
            for field in formula_fields:
                value = safe_trade.get(field)
                if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@", "\\t", "\\r")):
                    safe_trade[field] = "'" + value
            writer.writerow(safe_trade)
        file_buffer = BytesIO(text_buffer.getvalue().encode("utf-8-sig"))
        await update.effective_message.reply_document(
            document=InputFile(file_buffer, filename="bullvanta_trades.csv"),
            caption="🐂 Your private BullVanta trade export.",
        )
    except Exception:
        await update.effective_message.reply_text("I couldn't export your journal. Please try again.")


async def calendar_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show a compact monthly view of the user's trading activity."""
    if not update.effective_message:
        return
    now = datetime.now(timezone.utc)
    try:
        if context.args:
            if len(context.args) != 1:
                raise ValueError
            year_text, month_text = context.args[0].split("-", 1)
            year, month = int(year_text), int(month_text)
            if len(year_text) != 4 or len(month_text) != 2 or not 1 <= month <= 12:
                raise ValueError
        else:
            year, month = now.year, now.month
    except ValueError:
        await update.effective_message.reply_text("Usage: /calendar or /calendar YYYY-MM (example: /calendar 2027-01)")
        return
    try:
        from trading.calendar import build_month_calendar
        trades = await asyncio.to_thread(list_trades, update.effective_user, 1000)
        days = build_month_calendar(trades, year, month)
        if not days:
            await update.effective_message.reply_text(f"📅 No recorded trade activity for {year}-{month:02d}.")
            return
        lines = [f"📅 TRADING CALENDAR · {year}-{month:02d}", ""]
        for day, item in days.items():
            pnl = f" · P/L {_money(item['pnl'])}" if item["closed"] else ""
            lines.append(
                f"{day[-2:]}  +{item['opened']} opened · {item['closed']} closed{pnl}"
            )
        await update.effective_message.reply_text("\n".join(lines))
    except Exception:
        await update.effective_message.reply_text("I couldn't load your trading calendar. Please check the database connection.")
