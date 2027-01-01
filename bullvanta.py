# BullVanta runtime module
# Deployment runtime source. The Colab notebook remains a development artifact.
# Supply credentials through environment variables; never commit them.


# ==========================================================
# 🐂 BULLVANTA CELL 10 - PART 1
# IMPORTS, CONNECTIONS, USER REGISTRATION
# AND TRADE DETECTION
# ==========================================================

import os
import re
import asyncio
import hashlib
from datetime import datetime, timezone

# ==========================================================
# RUNTIME CONFIGURATION
# Dependencies are installed by the host/container, never at runtime.
# Secrets are supplied as environment variables and are never committed.
# ==========================================================

from supabase import create_client
from report_import import parse_trade_report
from performance import calculate_performance
from trading_calendar import summarize_month, trade_activity_date

SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip()
SUPABASE_KEY = (
    os.environ.get("SUPABASE_SECRET_KEY")
    or os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
    or ""
).strip()
BOT_TOKEN = os.environ.get("BULLVANTA_TOKEN", "").strip()

if not SUPABASE_URL or not SUPABASE_KEY:
    raise RuntimeError("Missing SUPABASE_URL or server-side Supabase secret key.")

if not BOT_TOKEN:
    raise RuntimeError("Missing BULLVANTA_TOKEN.")

try:
    ADMIN_IDS = {
        int(value.strip())
        for value in os.environ.get("BULLVANTA_ADMIN_IDS", "").split(",")
        if value.strip()
    }
except ValueError as error:
    raise RuntimeError("BULLVANTA_ADMIN_IDS must be comma-separated Telegram numeric IDs.") from error

# ==========================================================
# IMPORT LIBRARIES
# ==========================================================

import cv2
import pytesseract
import numpy as np

from PIL import Image

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    BotCommand,
    BotCommandScopeChat,
    BotCommandScopeDefault,
    ForceReply
)

from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)

# ==========================================================
# SUPABASE CONNECTION
# ==========================================================

supabase = create_client(
    SUPABASE_URL,
    SUPABASE_KEY
)

# ==========================================================
# BULLVANTA CONFIGURATION
# ==========================================================

UPLOAD_FOLDER = os.environ.get("BULLVANTA_UPLOAD_DIR", "/tmp/bullvanta_uploads")

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

print("🐂 BULLVANTA SUPABASE CONNECTION INITIALIZED")


# ==========================================================
# USER REGISTRATION
# ==========================================================

def register_user(telegram_user):

    if not telegram_user:
        raise ValueError(
            "Telegram user information is missing."
        )

    result = (
        supabase.table("users")
        .upsert(
            {
                "telegram_user_id": telegram_user.id,
                "first_name": telegram_user.first_name or "",
                "last_name": telegram_user.last_name or ""
            },
            on_conflict="telegram_user_id"
        )
        .execute()
    )

    if not result.data:
        raise Exception(
            "User registration returned no database record."
        )

    return result.data[0]["id"]


# ==========================================================
# NUMBER HELPERS
# ==========================================================

NUMBER_PATTERN = r"(?<!\w)-?\d[\d, ]*\.\d{1,8}"


def clean_number(value):

    if not value:
        return None

    try:

        cleaned = (
            value
            .replace(",", "")
            .replace(" ", "")
        )

        return float(cleaned)

    except (ValueError, TypeError):
        return None


# ==========================================================
# TRADE DETECTION (CONSERVATIVE LABEL-BASED PARSER)
# ==========================================================

from trade_parser import parse_trade_text


def detect_trade(text):
    """Compatibility wrapper for the standalone, tested OCR parser."""
    return parse_trade_text(text)


print("🐂 BULLVANTA PART 1 LOADED")



# ==========================================================
# 🐂 BULLVANTA CELL 10 - PART 2
# TELEGRAM COMMANDS AND SCREENSHOT OCR
# ==========================================================


# ==========================================================
# MAIN TELEGRAM MENU
# ==========================================================

def main_menu_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("📊 Dashboard", callback_data="menu:dashboard"),
            InlineKeyboardButton("📚 Journal", callback_data="menu:history"),
        ],
        [
            InlineKeyboardButton("➕ Add Trade", callback_data="menu:addtrade"),
            InlineKeyboardButton("📸 Screenshot", callback_data="menu:upload"),
        ],
        [
            InlineKeyboardButton("🗓 Calendar", callback_data="menu:calendar"),
            InlineKeyboardButton("👤 Profile", callback_data="menu:profile"),
        ],
        [
            InlineKeyboardButton("📂 Import Report", callback_data="menu:import"),
            InlineKeyboardButton("❔ Help", callback_data="menu:help"),
        ],
    ])


def main_menu_text():
    return (
        "🐂 BULLVANTA\\n"
        "YOUR TRADING JOURNAL\\n\\n"
        "Track your trades. Review your performance. Build consistency.\\n\\n"
        "Choose an action below."
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        register_user(update.effective_user)
        await update.effective_message.reply_text(
            main_menu_text(),
            reply_markup=main_menu_keyboard()
        )
    except Exception as error:
        print("START ERROR:", repr(error))
        await update.effective_message.reply_text(
            "❌ Could not open BullVanta. Please try again."
        )


async def menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    action = (query.data or "").split(":", 1)[-1]

    if action == "home":
        await query.edit_message_text(
            main_menu_text(),
            reply_markup=main_menu_keyboard()
        )
    elif action == "dashboard":
        await dashboard(update, context)
    elif action == "history":
        await history(update, context)
    elif action == "profile":
        await profile(update, context)
    elif action == "addtrade":
        await add_trade_command(update, context)
    elif action == "upload":
        await upload_command(update, context)
    elif action == "import":
        await import_trade_report_command(update, context)
    elif action == "calendar":
        now = datetime.now(timezone.utc)
        await _calendar_screen(
            query.message, query.from_user, now.year, now.month, edit=False
        )
    elif action == "help":
        await help_command(update, context)
    else:
        await query.message.reply_text("That menu action is not available.")


# ==========================================================
# HELP COMMAND
# ==========================================================

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        "🐂 BULLVANTA HELP\\n\\n"
        "QUICK START\\n"
        "• Add Trade — enter a trade manually.\\n"
        "• Screenshot — upload a trading screenshot for review.\\n"
        "• Import Report — upload an MT4/MT5 CSV or HTML report.\\n"
        "• Dashboard — review your recorded performance.\\n"
        "• Journal — browse recent trades.\\n"
        "• Calendar — review trading activity by date.\\n\\n"
        "COMMANDS\\n"
        "/start — Open the main menu\\n"
        "/dashboard — View performance\\n"
        "/addtrade — Record a trade manually\\n"
        "/upload — Upload a screenshot\\n"
        "/import — Import a broker report\\n"
        "/history — View recent trades\\n"
        "/calendar — Open trading calendar\\n"
        "/profile — View your profile\\n"
        "/help — Show help",
        reply_markup=main_menu_keyboard()
    )


# ==========================================================
# UPLOAD COMMAND
# ==========================================================

async def upload_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    await update.effective_message.reply_text(
        "📸 BULLVANTA SCREENSHOT UPLOAD\n\n"
        "Send your trading screenshot here.\n\n"
        "I'll read the trade details and ask you to confirm them."
    )


async def import_trade_report_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        "📂 BULLVANTA REPORT IMPORT\n\n"
        "Upload an MT4/MT5 CSV, HTML or HTM trade-history report.\n"
        "I'll preview recognised trades and excluded rows before anything is saved.\n\n"
        "Only confirm after checking the preview."
    )


async def receive_report_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    document = message.document if message else None
    if not document:
        return

    file_name = document.file_name or "trade-report"
    extension = file_name.lower().rsplit(".", 1)[-1] if "." in file_name else ""
    if extension not in {"csv", "html", "htm"}:
        await message.reply_text("⚠️ Unsupported file. Please upload a CSV, HTML or HTM report.")
        return
    if document.file_size and document.file_size > 5 * 1024 * 1024:
        await message.reply_text("⚠️ This report is larger than 5 MB. Please export a smaller report.")
        return

    temp_path = None
    try:
        user_id = register_user(update.effective_user)
        telegram_file = await document.get_file()
        safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", os.path.basename(file_name))[:100]
        temp_path = os.path.join(
            UPLOAD_FOLDER,
            f"report_{update.effective_user.id}_{update.effective_message.message_id}_{safe_name}"
        )
        await telegram_file.download_to_drive(temp_path)

        with open(temp_path, "rb") as source:
            raw_bytes = source.read()
        report_hash = "report:" + hashlib.sha256(raw_bytes).hexdigest()

        if find_existing_trade(user_id, report_hash):
            await message.reply_text(
                "⚠️ THIS REPORT HAS ALREADY BEEN IMPORTED.\n\n"
                "BullVanta found this exact report in your trade history, so it was not imported again."
            )
            return

        try:
            content = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError:
            content = raw_bytes.decode("cp1252", errors="replace")

        parsed = parse_trade_report(content, safe_name)
        trades = parsed.get("trades", [])
        errors = parsed.get("errors", [])
        if not trades:
            details = "\n".join(errors[:5]) or "No valid trade rows were found."
            await message.reply_text(
                "❌ NO IMPORTABLE TRADES FOUND\n\n" + details
            )
            return
        if len(trades) > 200:
            await message.reply_text(
                f"⚠️ This report contains {len(trades)} valid trades. "
                "For safety, import reports in batches of 200 rows or fewer."
            )
            return

        context.user_data["pending_report_import"] = {
            "user_id": user_id,
            "telegram_user_id": update.effective_user.id,
            "telegram_chat_id": update.effective_chat.id,
            "report_hash": report_hash,
            "trades": trades,
        }
        preview_lines = []
        for index, trade in enumerate(trades[:5], start=1):
            preview_lines.append(
                f"{index}. {trade['symbol']} {trade['direction'].upper()} · "
                f"{trade.get('trade_status', 'open').upper()} · "
                f"Entry {trade.get('entry_price', '—')} · "
                f"P/L {trade.get('pnl_amount', '—')}"
            )
        extra = f"\n…and {len(trades) - 5} more trade(s)." if len(trades) > 5 else ""
        warning_text = (
            f"\n\nRows excluded: {len(errors)}"
            + ("\n" + "\n".join(errors[:3]) if errors else "")
        )
        preview_rows_text = "\n".join(preview_lines)
        preview = (
            "🐂 BULLVANTA REPORT REVIEW\n\n"
            f"File: {safe_name}\n"
            f"Valid trades: {len(trades)}\n"
            f"Total data rows: {parsed.get('total_rows', len(trades))}\n"
            f"{preview_rows_text}{extra}"
            f"{warning_text}\n\n"
            "Nothing has been saved yet. Confirm to import these trades."
        )
        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ IMPORT TRADES", callback_data="import_report_confirm"),
            InlineKeyboardButton("❌ CANCEL", callback_data="import_report_cancel"),
        ]])
        review = await message.reply_text(preview, reply_markup=keyboard)
        context.user_data["pending_report_import"]["confirmation_message_id"] = review.message_id

    except Exception as error:
        print("REPORT IMPORT ERROR:", repr(error))
        await message.reply_text(
            "❌ BullVanta could not read this report. Your trade history has not been changed."
        )
    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError as cleanup_error:
                print("REPORT CLEANUP ERROR:", repr(cleanup_error))


async def report_import_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    pending = context.user_data.get("pending_report_import")
    if not pending:
        await query.answer("This report review has expired.", show_alert=True)
        return
    if pending.get("telegram_user_id") != query.from_user.id:
        await query.answer("This report review does not belong to you.", show_alert=True)
        return
    if not query.message or pending.get("telegram_chat_id") != query.message.chat_id:
        await query.answer("Please confirm the report in the chat where you uploaded it.", show_alert=True)
        return
    if pending.get("confirmation_message_id") != query.message.message_id:
        await query.answer("This report confirmation has expired.", show_alert=True)
        return

    await query.answer()
    if query.data == "import_report_cancel":
        context.user_data.pop("pending_report_import", None)
        await query.edit_message_text("❌ REPORT IMPORT CANCELLED. No trades were saved.")
        return
    if query.data != "import_report_confirm":
        await query.answer("Unknown import action.", show_alert=True)
        return

    try:
        if find_existing_trade(pending["user_id"], pending["report_hash"]):
            context.user_data.pop("pending_report_import", None)
            await query.edit_message_text(
                "⚠️ THIS REPORT HAS ALREADY BEEN IMPORTED. No duplicate trades were added."
            )
            return

        now = datetime.now(timezone.utc).isoformat()
        rows = []
        for item in pending["trades"]:
            row = {
                "user_id": pending["user_id"],
                "symbol": item["symbol"],
                "direction": item["direction"],
                "trade_status": item.get("trade_status", "open"),
                "currency": item.get("currency") or "USD",
                "screenshot_hash": pending["report_hash"],
                "telegram_chat_id": pending["telegram_chat_id"],
                "updated_at": now,
            }
            for field in (
                "timeframe", "entry_price", "exit_price", "stop_loss",
                "take_profit", "position_size", "pnl_amount", "pnl_percent",
                "opened_at", "closed_at", "outcome"
            ):
                if item.get(field) is not None:
                    row[field] = item[field]
            rows.append(row)

        saved = supabase.table("trades").insert(rows).execute()
        saved_count = len(saved.data or [])
        if saved_count != len(rows):
            raise RuntimeError(
                f"Expected {len(rows)} inserted rows but received {saved_count}."
            )
        context.user_data.pop("pending_report_import", None)
        await query.edit_message_text(
            "✅ REPORT IMPORT COMPLETE\n\n"
            f"Trades imported: {saved_count}\n"
            "Your BullVanta trade journal has been updated."
        )
    except Exception as error:
        print("REPORT SAVE ERROR:", repr(error))
        await query.edit_message_text(
            "❌ IMPORT FAILED. No success was reported. Please check your journal before retrying."
        )


# ==========================================================
# SCREENSHOT DUPLICATE CHECK
# ==========================================================

def find_existing_trade(user_id, screenshot_hash):

    result = (
        supabase.table("trades")
        .select("id")
        .eq("user_id", user_id)
        .eq("screenshot_hash", screenshot_hash)
        .limit(1)
        .execute()
    )

    return bool(result.data)


# ==========================================================
# RECEIVE SCREENSHOT
# ==========================================================

async def receive_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):

    user = update.effective_user

    if not update.message or not update.message.photo:
        return

    file_path = None

    try:

        # REGISTER USER
        user_id = register_user(user)

        # GET HIGHEST-QUALITY TELEGRAM PHOTO
        photo = update.message.photo[-1]

        telegram_file = await photo.get_file()

        file_path = os.path.join(
            UPLOAD_FOLDER,
            f"{user.id}_{update.message.message_id}.jpg"
        )

        await telegram_file.download_to_drive(file_path)

        # CREATE SCREENSHOT HASH
        with open(file_path, "rb") as image_file:

            screenshot_hash = hashlib.sha256(
                image_file.read()
            ).hexdigest()

        # CHECK FOR DUPLICATE
        if find_existing_trade(user_id, screenshot_hash):

            await update.message.reply_text(
                "⚠️ THIS SCREENSHOT HAS ALREADY BEEN RECORDED.\n\n"
                "BullVanta detected an existing trade with this screenshot."
            )

            return

        # READ IMAGE
        image = cv2.imread(file_path)

        if image is None:

            await update.message.reply_text(
                "❌ I couldn't read that image.\n\n"
                "Please upload the screenshot again."
            )

            return

        # IMAGE PREPROCESSING
        gray = cv2.cvtColor(
            image,
            cv2.COLOR_BGR2GRAY
        )

        enlarged = cv2.resize(
            gray,
            None,
            fx=3,
            fy=3,
            interpolation=cv2.INTER_CUBIC
        )

        processed = cv2.threshold(
            enlarged,
            0,
            255,
            cv2.THRESH_BINARY + cv2.THRESH_OTSU
        )[1]

        # OCR EXTRACTION
        ocr_text = pytesseract.image_to_string(
            processed,
            config="--psm 6"
        )

        print("BULLVANTA OCR TEXT:", repr(ocr_text))

        # DETECT TRADE
        trade = detect_trade(ocr_text)

        if not trade["symbol"] or not trade["direction"]:

            await update.message.reply_text(
                "❌ I COULDN'T IDENTIFY THE TRADE.\n\n"
                "Please upload a clearer trading screenshot "
                "showing the symbol and BUY or SELL direction."
            )

            return

        # STORE PENDING TRADE FOR THIS TELEGRAM USER
        context.user_data["pending_trade"] = {
            **trade,
            "user_id": user_id,
            "telegram_user_id": user.id,
            "screenshot_hash": screenshot_hash,
            "ocr_text": ocr_text,
            "telegram_chat_id": update.effective_chat.id,
            "telegram_message_id": update.message.message_id
        }

        entry = trade["entry_price"]
        exit_price = trade["exit_price"]
        pnl = trade["pnl_amount"]

        # TRADE PREVIEW
        message = (
            "🐂 BULLVANTA TRADE DETECTED!\n\n"
            f"📊 Symbol: {trade['symbol']}\n"
            f"📈 Direction: {trade['direction'].upper()}\n"
            f"📍 Entry Price: {entry if entry is not None else 'Not detected'}\n"
            f"🎯 Exit Price: {exit_price if exit_price is not None else 'Not detected'}\n"
            f"💰 Profit/Loss: {pnl if pnl is not None else 'Not detected'}\n"
            f"📌 Status: {'NEEDS CONFIRMATION' if trade.get('needs_status_confirmation') else trade['trade_status'].upper()}\n\n"
            "Please check the details before confirming."
        )

        edit_keyboard = [
            [InlineKeyboardButton("✏️ Symbol", callback_data="edit_trade_field:symbol"),
             InlineKeyboardButton("✏️ Direction", callback_data="edit_trade_field:direction")],
            [InlineKeyboardButton("✏️ Entry", callback_data="edit_trade_field:entry_price"),
             InlineKeyboardButton("✏️ Exit", callback_data="edit_trade_field:exit_price"),
             InlineKeyboardButton("✏️ P/L", callback_data="edit_trade_field:pnl_amount")],
        ]

        # STATUS MUST BE CHOSEN BY THE USER WHEN OCR CANNOT PROVE IT.
        if trade.get("needs_status_confirmation"):
            keyboard = [
                [
                    InlineKeyboardButton("🟢 OPEN", callback_data="status_open"),
                    InlineKeyboardButton("🔒 CLOSED", callback_data="status_closed"),
                ],
                [InlineKeyboardButton("❌ CANCEL", callback_data="cancel_trade")],
            ]
            message += (
                "\n\n⚠️ I couldn't reliably determine whether this trade is open "
                "or closed. Choose its status to continue."
            )
        else:
            keyboard = [[
                InlineKeyboardButton("✅ CONFIRM", callback_data="confirm_trade"),
                InlineKeyboardButton("❌ CANCEL", callback_data="cancel_trade"),
            ]]

        keyboard.extend(edit_keyboard)

        # SEND TRADE PREVIEW
        preview_message = await update.message.reply_text(
            message,
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

        # SAVE CONFIRMATION MESSAGE ID
        context.user_data["pending_trade"]["confirmation_message_id"] = (
            preview_message.message_id
        )

    except Exception as error:

        print("SCREENSHOT ERROR:", str(error))

        await update.message.reply_text(
            "❌ SOMETHING WENT WRONG.\n\n"
            "BullVanta could not process your screenshot. "
            "Please try again."
        )

    finally:

        # REMOVE TEMPORARY IMAGE FILE
        if file_path and os.path.exists(file_path):

            try:

                os.remove(file_path)

            except Exception as cleanup_error:

                print("IMAGE CLEANUP ERROR:", str(cleanup_error))


print("🐂 BULLVANTA PART 2 LOADED")



# ==========================================================
# 🐂 BULLVANTA CELL 10 - PART 3
# TRADE SAVING AND CONFIRMATION BUTTONS
# ==========================================================


# ==========================================================
# SAVE TRADE TO SUPABASE
# ==========================================================

def save_trade(trade):

    # CHECK FOR EXISTING SCREENSHOT
    existing = find_existing_trade(
        trade["user_id"],
        trade["screenshot_hash"]
    )

    if existing:
        return None

    # PREPARE DATABASE DATA
    data = {
        "user_id": trade["user_id"],
        "symbol": trade["symbol"],
        "direction": trade["direction"],
        "entry_price": trade["entry_price"],
        "exit_price": trade["exit_price"],
        "pnl_amount": trade["pnl_amount"],
        "trade_status": trade["trade_status"],
        "outcome": trade["outcome"],
        "screenshot_hash": trade["screenshot_hash"],
        "ocr_text": trade["ocr_text"],
        "telegram_chat_id": trade["telegram_chat_id"],
        "telegram_message_id": trade["telegram_message_id"]
    }

    # RECORD CLOSING TIME FOR CLOSED TRADES
    if trade["trade_status"] == "closed":

        data["closed_at"] = datetime.now(
            timezone.utc
        ).isoformat()

    # INSERT TRADE
    result = (
        supabase.table("trades")
        .insert(data)
        .execute()
    )

    if not result.data:
        raise Exception(
            "Trade was not returned after database insertion."
        )

    return result.data[0]


# ==========================================================
# TRADE CONFIRMATION BUTTON HANDLER
# ==========================================================

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):

    query = update.callback_query

    await query.answer()

    # GET PENDING TRADE
    pending = context.user_data.get("pending_trade")

    if not pending:

        await query.edit_message_text(
            "⚠️ NO PENDING TRADE FOUND.\n\n"
            "Please upload the screenshot again."
        )

        return

    # CHECK USER OWNERSHIP
    if pending.get("telegram_user_id") != query.from_user.id:

        await query.answer(
            "⛔ This trade does not belong to you.",
            show_alert=True
        )

        return

    # CHECK CHAT OWNERSHIP
    if (
        query.message
        and pending.get("telegram_chat_id") != query.message.chat_id
    ):

        await query.answer(
            "⛔ This confirmation belongs to another chat.",
            show_alert=True
        )

        return

    # CHECK CONFIRMATION MESSAGE
    if (
        query.message
        and pending.get("confirmation_message_id")
        != query.message.message_id
    ):

        await query.answer(
            "⚠️ This confirmation has expired.",
            show_alert=True
        )

        return

    # EDIT A DETECTED FIELD BEFORE SAVING.
    if query.data.startswith("edit_trade_field:"):
        field = query.data.split(":", 1)[1]
        allowed = {"symbol", "direction", "entry_price", "exit_price", "pnl_amount"}
        if field not in allowed:
            await query.answer("That field cannot be edited.", show_alert=True)
            return
        context.user_data["pending_trade_edit_field"] = field
        labels = {
            "symbol": "symbol (e.g. XAUUSD or BTCUSDT)",
            "direction": "direction (BUY or SELL)",
            "entry_price": "entry price (number only)",
            "exit_price": "exit price (number only; send 0 to clear)",
            "pnl_amount": "profit/loss (number only; negative values are allowed; send 0 to clear)",
        }
        await query.message.reply_text(
            f"✏️ EDIT {field.replace('_', ' ').upper()}\n\n"
            f"Send the new {labels[field]}.",
            reply_markup=ForceReply(selective=True)
        )
        return

    # USER-SELECTED STATUS FOR AMBIGUOUS SCREENSHOTS
    if query.data in ("status_open", "status_closed"):
        selected_status = "open" if query.data == "status_open" else "closed"
        pending["trade_status"] = selected_status
        pending["needs_status_confirmation"] = False
        pnl = pending.get("pnl_amount")
        pending["outcome"] = (
            "win" if pnl is not None and pnl > 0
            else "loss" if pnl is not None and pnl < 0
            else "breakeven" if pnl is not None
            else None
        ) if selected_status == "closed" else None

        preview = (
            "🐂 BULLVANTA TRADE DETECTED!\n\n"
            f"📊 Symbol: {pending.get('symbol') or 'Not detected'}\n"
            f"📈 Direction: {(pending.get('direction') or 'Not detected').upper()}\n"
            f"📍 Entry Price: {pending.get('entry_price') if pending.get('entry_price') is not None else 'Not detected'}\n"
            f"🎯 Exit Price: {pending.get('exit_price') if pending.get('exit_price') is not None else 'Not detected'}\n"
            f"💰 Profit/Loss: {pending.get('pnl_amount') if pending.get('pnl_amount') is not None else 'Not detected'}\n"
            f"📌 Status: {selected_status.upper()}\n\n"
            "Please check the details before confirming."
        )
        keyboard = [
            [InlineKeyboardButton("✏️ Symbol", callback_data="edit_trade_field:symbol"),
             InlineKeyboardButton("✏️ Direction", callback_data="edit_trade_field:direction")],
            [InlineKeyboardButton("✏️ Entry", callback_data="edit_trade_field:entry_price"),
             InlineKeyboardButton("✏️ Exit", callback_data="edit_trade_field:exit_price"),
             InlineKeyboardButton("✏️ P/L", callback_data="edit_trade_field:pnl_amount")],
            [InlineKeyboardButton("✅ CONFIRM", callback_data="confirm_trade"),
             InlineKeyboardButton("❌ CANCEL", callback_data="cancel_trade")],
        ]
        await query.edit_message_text(
            preview,
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return

    # CANCEL TRADE
    if query.data == "cancel_trade":

        context.user_data.pop("pending_trade", None)

        await query.edit_message_text(
            "❌ TRADE CANCELLED.\n\n"
            "This trade was not saved."
        )

        return

    # CONFIRM TRADE
    if query.data == "confirm_trade":

        try:

            saved = save_trade(pending)

            # CHECK DUPLICATE
            if saved is None:

                context.user_data.pop("pending_trade", None)

                await query.edit_message_text(
                    "⚠️ THIS TRADE HAS ALREADY BEEN SAVED.\n\n"
                    "BullVanta detected a duplicate screenshot."
                )

                return

            # CLEAR PENDING TRADE AFTER SUCCESS
            context.user_data.pop("pending_trade", None)

            await query.edit_message_text(
                "✅ TRADE CONFIRMED AND SAVED!\n\n"
                "🐂 Your trade is now stored in BullVanta.\n\n"
                f"Database Trade ID:\n{saved['id']}"
            )

            print(
                "BULLVANTA TRADE SAVED:",
                saved["id"]
            )

        except Exception as error:

            print("TRADE SAVE ERROR:", str(error))

            await query.edit_message_text(
                "❌ TRADE COULD NOT BE SAVED.\n\n"
                "Your pending trade has not been cleared. "
                "Please try confirming again."
            )

        return

    # UNKNOWN CALLBACK
    await query.edit_message_text(
        "⚠️ Unknown trade action. Please upload your screenshot again."
    )


# ==========================================================
# BULLVANTA JOURNAL DASHBOARD, MANUAL ENTRY AND CARD ENGINE
# ==========================================================

from PIL import Image, ImageDraw, ImageFont, ImageFilter
from datetime import timedelta

CARD_BUCKET = os.environ.get("BULLVANTA_CARD_BUCKET", "bullvanta-cards")
CARD_OUTPUT_FOLDER = os.environ.get("BULLVANTA_CARD_OUTPUT_DIR", "/tmp/bullvanta_cards")
os.makedirs(CARD_OUTPUT_FOLDER, exist_ok=True)


def _card_font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold
        else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"
    ]
    for candidate in candidates:
        if os.path.exists(candidate):
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


def render_trade_result_card(trade, display_name, output_path):
    """Render an original BullVanta black/neon-green/gold trade card."""
    width, height = 1200, 1500
    image = Image.new("RGB", (width, height), (7, 11, 13))
    draw = ImageDraw.Draw(image)

    # Subtle grid and neon frame
    for x in range(0, width, 80):
        draw.line((x, 0, x, height), fill=(13, 27, 25), width=1)
    for y in range(0, height, 80):
        draw.line((0, y, width, y), fill=(13, 27, 25), width=1)
    draw.rounded_rectangle((28, 28, width-28, height-28), radius=34,
                           outline=(30, 235, 130), width=5)
    draw.rounded_rectangle((43, 43, width-43, height-43), radius=28,
                           outline=(151, 115, 43), width=2)

    green = (45, 245, 139)
    gold = (220, 177, 83)
    white = (240, 245, 242)
    muted = (145, 163, 156)
    pnl = float(trade.get("pnl_amount") or 0)
    positive = pnl > 0
    pnl_color = green if positive else ((255, 91, 91) if pnl < 0 else gold)
    direction = (trade.get("direction") or "—").upper()

    # Brand header and original abstract bull mark
    draw.text((78, 78), "BULLVANTA", font=_card_font(56, True), fill=white)
    draw.text((82, 145), "TRADING JOURNAL  /  VERIFIED RECORD", font=_card_font(19, True), fill=gold)
    # Stylised bull-horn emblem (original geometric mark)
    draw.polygon([(1000, 90), (1090, 65), (1050, 145), (1020, 132)], fill=gold)
    draw.polygon([(1100, 90), (1010, 65), (1050, 145), (1080, 132)], fill=green)
    draw.ellipse((1020, 115, 1080, 175), outline=green, width=7)

    draw.line((78, 205, 1122, 205), fill=(54, 82, 69), width=2)
    draw.text((82, 245), str(trade.get("symbol") or "UNKNOWN").upper(),
              font=_card_font(74, True), fill=white)
    dir_color = green if direction == "BUY" else (255, 111, 111)
    draw.rounded_rectangle((82, 345, 310, 415), radius=18, fill=(20, 38, 32),
                           outline=dir_color, width=3)
    draw.text((112, 358), direction, font=_card_font(34, True), fill=dir_color)
    status = (trade.get("trade_status") or "closed").upper()
    draw.text((350, 365), status, font=_card_font(25, True), fill=gold)

    draw.text((82, 475), "NET PROFIT / LOSS", font=_card_font(25, True), fill=muted)
    pnl_text = f"{pnl:+,.2f} {trade.get('currency') or 'USD'}"
    draw.text((78, 525), pnl_text, font=_card_font(82, True), fill=pnl_color)

    # Details grid
    details = [
        ("ENTRY", trade.get("entry_price")),
        ("EXIT", trade.get("exit_price")),
        ("STOP LOSS", trade.get("stop_loss")),
        ("TAKE PROFIT", trade.get("take_profit")),
        ("POSITION SIZE", trade.get("position_size")),
        ("R MULTIPLE", trade.get("pnl_r"))
    ]
    start_y = 700
    cell_w, cell_h = 490, 150
    for index, (label, value) in enumerate(details):
        col, row = index % 2, index // 2
        x = 82 + col * 536
        y = start_y + row * 180
        draw.rounded_rectangle((x, y, x+cell_w, y+cell_h), radius=20,
                               fill=(15, 23, 23), outline=(54, 83, 67), width=2)
        draw.text((x+28, y+22), label, font=_card_font(20, True), fill=gold)
        shown = "—" if value is None else f"{float(value):,.4f}".rstrip("0").rstrip(".")
        draw.text((x+28, y+68), shown, font=_card_font(34, True), fill=white)

    date_value = trade.get("closed_at") or trade.get("opened_at") or trade.get("created_at")
    date_text = str(date_value or "Date unavailable")[:10]
    draw.line((82, 1285, 1118, 1285), fill=(54, 82, 69), width=2)
    draw.text((82, 1320), f"TRADER  {str(display_name or 'BULLVANTA TRADER')[:28]}",
              font=_card_font(25, True), fill=white)
    draw.text((82, 1370), f"TRADE DATE  {date_text}",
              font=_card_font(20), fill=muted)
    draw.text((825, 1370), "BULLVANTA.COM", font=_card_font(20, True), fill=green)

    image.save(output_path, format="PNG", optimize=True)
    return output_path



async def journal_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    action = (query.data or "").split(":", 1)[-1]
    if action == "add":
        await add_trade_command(update, context)
        return
    if action == "dashboard":
        await dashboard(update, context)
        return
    if action == "history":
        try:
            user_id = register_user(query.from_user)
            result = (supabase.table("trades").select("*")
                      .eq("user_id", user_id)
                      .order("created_at", desc=True).limit(10).execute())
            trades = result.data or []
            if not trades:
                await query.message.reply_text("📚 Your journal is empty. Choose Record Trade to add your first trade.")
                return
            lines = ["🐂 YOUR TRADE JOURNAL", ""]
            for item in trades:
                lines.append(
                    f"{item.get('symbol','—')} · {str(item.get('direction','—')).upper()} · "
                    f"{str(item.get('trade_status','—')).upper()}\n"
                    f"P&L: {float(item.get('pnl_amount') or 0):,.2f} {item.get('currency') or ''}\n"
                    f"ID: {item.get('id')}"
                )
                lines.append("──────────────")
            await query.message.reply_text("\n".join(lines))
        except Exception as error:
            print("JOURNAL HISTORY CALLBACK ERROR:", repr(error))
            await query.message.reply_text("❌ Could not load your trade history.")
        return
    await query.message.reply_text("⚠️ Unknown journal action.")




def _month_shift(year: int, month: int, offset: int) -> tuple[int, int]:
    index = year * 12 + month - 1 + offset
    return index // 12, index % 12 + 1


async def _calendar_screen(message, telegram_user, year: int, month: int, selected_day=None, edit=False):
    user_id = register_user(telegram_user)
    result = (supabase.table("trades").select("*")
              .eq("user_id", user_id).execute())
    trades = result.data or []
    month_data = summarize_month(trades, year, month)
    month_name = datetime(year, month, 1).strftime("%B %Y")

    if selected_day is not None:
        selected = [
            trade for trade in trades
            if trade_activity_date(trade) == selected_day
        ]
        lines = [f"🐂 BULLVANTA CALENDAR · {selected_day:%d %B %Y}", ""]
        if not selected:
            lines.append("No trades recorded for this day.")
        for trade in selected[:15]:
            symbol = str(trade.get("symbol") or "—").upper()
            direction = str(trade.get("direction") or "—").upper()
            status = str(trade.get("trade_status") or "—").upper()
            pnl = trade.get("pnl_amount")
            currency = str(trade.get("currency") or "").upper()
            try:
                pnl_text = f"{float(pnl):+,.2f} {currency}".strip() if pnl is not None else "P&L not recorded"
            except (TypeError, ValueError):
                pnl_text = "P&L not recorded"
            lines.append(f"• {symbol} · {direction} · {status}\n  {pnl_text}")
        if len(selected) > 15:
            lines.append(f"\nShowing 15 of {len(selected)} trades.")
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("⬅️ Back to month", callback_data=f"calendar:month:{year:04d}-{month:02d}")]
        ])
        text = "\n".join(lines)
        if edit:
            await message.edit_text(text, reply_markup=keyboard)
        else:
            await message.reply_text(text, reply_markup=keyboard)
        return

    lines = [
        f"🐂 BULLVANTA TRADING CALENDAR",
        f"{month_name}",
        f"Closed: {month_data['monthly_closed']}  ·  Open: {month_data['monthly_open']}",
    ]
    if month_data["monthly_pnl"]:
        lines.append("MONTH P&L")
        for currency, amount in sorted(month_data["monthly_pnl"].items()):
            lines.append(f"{currency}: {amount:+,.2f}")
    else:
        lines.append("No realised P&L recorded this month.")
    lines.extend(["", "Tap a date to view its trades.", ""])
    lines.append("Mo  Tu  We  Th  Fr  Sa  Su")

    keyboard_rows = []
    import calendar as pycalendar
    for week in pycalendar.monthcalendar(year, month):
        row = []
        for day in week:
            if day == 0:
                row.append(InlineKeyboardButton("·", callback_data="calendar:none"))
            else:
                count = month_data["daily_counts"].get(day, 0)
                label = f"{day:02d}" if count == 0 else f"{day:02d}·{count}"
                row.append(InlineKeyboardButton(
                    label, callback_data=f"calendar:day:{year:04d}-{month:02d}-{day:02d}"
                ))
        keyboard_rows.append(row)
    previous_year, previous_month = _month_shift(year, month, -1)
    next_year, next_month = _month_shift(year, month, 1)
    keyboard_rows.extend([
        [
            InlineKeyboardButton("‹ Previous", callback_data=f"calendar:month:{previous_year:04d}-{previous_month:02d}"),
            InlineKeyboardButton("Today", callback_data="calendar:today"),
            InlineKeyboardButton("Next ›", callback_data=f"calendar:month:{next_year:04d}-{next_month:02d}"),
        ],
        [InlineKeyboardButton("📊 Dashboard", callback_data="journal:dashboard")],
    ])
    keyboard = InlineKeyboardMarkup(keyboard_rows)
    text = "\n".join(lines)
    if edit:
        await message.edit_text(text, reply_markup=keyboard)
    else:
        await message.reply_text(text, reply_markup=keyboard)


async def calendar_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    now = datetime.now(timezone.utc)
    try:
        await _calendar_screen(update.effective_message, update.effective_user, now.year, now.month)
    except Exception as error:
        print("TRADING CALENDAR ERROR:", repr(error))
        await update.effective_message.reply_text("❌ Could not load your trading calendar.")


async def calendar_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = (query.data or "").split(":")
    if len(data) == 2 and data[1] == "none":
        return
    try:
        if len(data) == 2 and data[1] == "today":
            now = datetime.now(timezone.utc)
            year, month = now.year, now.month
            selected_day = None
        elif len(data) == 3 and data[1] == "month":
            year, month = (int(part) for part in data[2].split("-", 1))
            selected_day = None
        elif len(data) == 3 and data[1] == "day":
            selected_day = datetime.strptime(data[2], "%Y-%m-%d").date()
            year, month = selected_day.year, selected_day.month
        else:
            return
        await _calendar_screen(query.message, query.from_user, year, month, selected_day, edit=True)
    except Exception as error:
        print("TRADING CALENDAR CALLBACK ERROR:", repr(error))
        await query.message.reply_text("❌ Could not load that calendar view.")


async def dashboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        user_id = register_user(update.effective_user)
        result = (supabase.table("trades").select("*")
                  .eq("user_id", user_id).execute())
        trades = result.data or []
        stats = calculate_performance(trades)
        lines = [
            "🐂 BULLVANTA  |  TRADING DASHBOARD",
            "",
            f"TOTAL TRADES     {stats['total_trades']}",
            f"OPEN TRADES      {stats['open_trades']}",
            f"CLOSED TRADES    {stats['closed_trades']}",
            f"CLOSED W/O P&L   {stats['closed_without_pnl']}",
            "",
            "REALIZED PERFORMANCE",
        ]
        if not stats["currencies"]:
            lines.append("No closed trades with recorded P&L yet.")
        for currency, item in stats["currencies"].items():
            lines.extend([
                "",
                f"[{currency}]",
                f"NET P&L          {item['net_pnl']:,.2f}",
                f"WINS / LOSSES    {item['wins']} / {item['losses']}",
                f"BREAKEVEN        {item['breakeven']}",
                f"WIN RATE         {item['win_rate']:.1f}%" if item["win_rate"] is not None else "WIN RATE         —",
                f"AVG WIN          {item['average_win']:,.2f}" if item["average_win"] is not None else "AVG WIN          —",
                f"AVG LOSS         {item['average_loss']:,.2f}" if item["average_loss"] is not None else "AVG LOSS         —",
                f"PROFIT FACTOR    {item['profit_factor']:.2f}" if item["profit_factor"] is not None else "PROFIT FACTOR    —",
                f"MAX P&L DD       {item['max_realised_pnl_drawdown']:,.2f}",
                f"R MULTIPLE       {item['average_r']:.2f} avg ({item['r_trade_count']} trades)" if item["average_r"] is not None else "R MULTIPLE       Not enough recorded R data",
            ])
        if stats["currencies"]:
            lines.extend(["", "MONTHLY P&L"])
            for currency, item in stats["currencies"].items():
                for month, value in list(item["monthly_pnl"].items())[-6:]:
                    lines.append(f"{month}  {value:+,.2f} {currency}")
            lines.extend(["", "YEARLY P&L"])
            for currency, item in stats["currencies"].items():
                for year, value in item["yearly_pnl"].items():
                    lines.append(f"{year}  {value:+,.2f} {currency}")
        lines.extend(["", "Drawdown is measured from cumulative realized P&L, not account equity.", "Choose an action below."])
        keyboard = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("➕ Add Trade", callback_data="journal:add"),
                InlineKeyboardButton("📚 Journal", callback_data="journal:history"),
            ],
            [
                InlineKeyboardButton("🗓 Calendar", callback_data="calendar:today"),
                InlineKeyboardButton("🔄 Refresh", callback_data="journal:dashboard"),
            ],
            [InlineKeyboardButton("🏠 Main Menu", callback_data="menu:home")],
        ])
        await update.effective_message.reply_text("\n".join(lines), reply_markup=keyboard)
    except Exception as error:
        print("DASHBOARD ERROR:", repr(error))
        await update.effective_message.reply_text("❌ Could not load your dashboard.")

async def add_trade_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["pending_manual_trade"] = True
    await update.effective_message.reply_text(
        "➕ BULLVANTA MANUAL TRADE ENTRY\n\n"
        "Send the details in this order, separated by commas:\n"
        "SYMBOL, BUY/SELL, ENTRY, EXIT, STOP_LOSS, TAKE_PROFIT, SIZE, P&L, CURRENCY\n\n"
        "Example:\nXAUUSD, BUY, 2300, 2320, 2280, 2340, 0.10, 200, USD\n\n"
        "Use 0 for an unknown optional number. This creates a CLOSED trade record."
    )


async def save_manual_trade_message(update, context):
    values = [part.strip() for part in (update.effective_message.text or "").split(",")]
    if len(values) != 9:
        await update.effective_message.reply_text(
            "⚠️ I need exactly 9 comma-separated fields. Please try again."
        )
        return
    symbol, direction = values[0].upper(), values[1].lower()
    if not re.fullmatch(r"[A-Z0-9._-]{2,20}", symbol) or direction not in ("buy", "sell"):
        await update.effective_message.reply_text("⚠️ Check the instrument and BUY/SELL direction.")
        return
    nums = [clean_number(v) for v in values[2:8]]
    if any(v is None for v in nums):
        await update.effective_message.reply_text("⚠️ Numeric fields must contain valid numbers.")
        return
    entry, exit_price, stop, target, size, pnl = nums
    if entry <= 0 or exit_price <= 0 or size < 0:
        await update.effective_message.reply_text("⚠️ Entry and exit must be above zero; size cannot be negative.")
        return
    outcome = "win" if pnl > 0 else ("loss" if pnl < 0 else "breakeven")
    now = datetime.now(timezone.utc).isoformat()
    try:
        user_id = register_user(update.effective_user)
        data = {
            "user_id": user_id, "symbol": symbol, "direction": direction,
            "entry_price": entry, "exit_price": exit_price,
            "stop_loss": stop or None, "take_profit": target or None,
            "position_size": size or None, "pnl_amount": pnl,
            "currency": (values[8] or "USD").upper(),
            "trade_status": "closed", "outcome": outcome,
            "opened_at": now, "closed_at": now
        }
        saved = supabase.table("trades").insert(data).execute()
        if not saved.data:
            raise Exception("No trade row returned.")
        context.user_data.pop("pending_manual_trade", None)
        trade = saved.data[0]
        await update.effective_message.reply_text(
            "✅ TRADE SAVED TO YOUR JOURNAL\n\n"
            f"{symbol} {direction.upper()}\n"
            f"Result: {outcome.upper()}\nP&L: {pnl:,.2f} {data['currency']}\n"
            f"Trade ID: {trade['id']}\n\n"
            "Use /card " + str(trade["id"]) + " to generate its BullVanta card."
        )
    except Exception as error:
        print("MANUAL TRADE SAVE ERROR:", repr(error))
        await update.effective_message.reply_text(
            "❌ The trade could not be saved. Your entry is still pending; check the details and retry."
        )


async def generate_trade_card(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        if not context.args:
            await update.effective_message.reply_text("Use /card TRADE_ID, or /card latest.")
            return
        user_id = register_user(update.effective_user)
        query = supabase.table("trades").select("*").eq("user_id", user_id)
        if context.args[0].lower() == "latest":
            result = query.order("created_at", desc=True).limit(1).execute()
        else:
            result = query.eq("id", context.args[0]).limit(1).execute()
        if not result.data:
            await update.effective_message.reply_text("❌ I couldn't find that trade in your journal.")
            return
        trade = result.data[0]
        profile = (supabase.table("user_profiles").select("display_name")
                   .eq("user_id", user_id).limit(1).execute())
        display_name = (profile.data[0].get("display_name") if profile.data else None)
        if not display_name:
            display_name = update.effective_user.username or update.effective_user.first_name or "BullVanta Trader"
        if trade.get("trade_status") != "closed":
            await update.effective_message.reply_text("⚠️ Trade Result Cards are available for closed trades.")
            return

        safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", str(trade["id"]))
        output_path = os.path.join(CARD_OUTPUT_FOLDER, f"{safe_id}_{int(datetime.now().timestamp())}.png")
        render_trade_result_card(trade, display_name, output_path)
        storage_path = f"{user_id}/{os.path.basename(output_path)}"
        with open(output_path, "rb") as card_file:
            supabase.storage.from_(CARD_BUCKET).upload(
                storage_path, card_file,
                {"content-type": "image/png", "upsert": "false"}
            )
        card_row = supabase.table("generated_cards").insert({
            "user_id": user_id, "trade_id": trade["id"],
            "card_type": "trade_result", "image_path": storage_path,
            "caption": f"{trade.get('symbol')} {trade.get('direction','').upper()} | {float(trade.get('pnl_amount') or 0):+.2f} {trade.get('currency') or 'USD'}",
            "is_public": False
        }).execute()
        if not card_row.data:
            raise Exception("Card metadata was not saved.")
        with open(output_path, "rb") as photo:
            await update.effective_message.reply_photo(
                photo=photo,
                caption="🐂 BULLVANTA TRADE RESULT CARD\nYour trading result, professionally presented."
            )
    except Exception as error:
        print("CARD GENERATION ERROR:", repr(error))
        await update.effective_message.reply_text(
            "❌ Card generation failed. Your original trade record has not been changed."
        )


print("🐂 BULLVANTA JOURNAL AND CARD ENGINE LOADED")


print("🐂 BULLVANTA PART 3 LOADED")



# ==========================================================
# 🐂 BULLVANTA CELL 10 - PART 4
# PROFILE, HISTORY, USER DELETION AND ADMIN PANEL
# ==========================================================


# ==========================================================
# USER PROFILE
# ==========================================================

async def profile(update: Update, context: ContextTypes.DEFAULT_TYPE):

    try:

        user_id = register_user(update.effective_user)

        user_result = (
            supabase.table("users")
            .select("*")
            .eq("id", user_id)
            .limit(1)
            .execute()
        )

        if not user_result.data:
            raise Exception("User profile not found.")

        user = user_result.data[0]

        profile_result = (
            supabase.table("user_profiles")
            .select("*")
            .eq("user_id", user_id)
            .limit(1)
            .execute()
        )

        profile_data = (
            profile_result.data[0]
            if profile_result.data
            else {}
        )

        display_name = (
            profile_data.get("display_name")
            or f"{user.get('first_name') or ''} {user.get('last_name') or ''}".strip()
            or "BullVanta Trader"
        )

        bio = profile_data.get("bio") or ""

        if not profile_result.data:
            supabase.table("user_profiles").upsert(
                {
                    "user_id": user_id,
                    "display_name": display_name
                },
                on_conflict="user_id"
            ).execute()

        trades_result = (
            supabase.table("trades")
            .select("*")
            .eq("user_id", user_id)
            .execute()
        )

        trades = trades_result.data or []

        stats = calculate_performance(trades)
        total = stats["total_trades"]
        closed = [trade for trade in trades if trade.get("trade_status") == "closed"]
        wins = sum(item["wins"] for item in stats["currencies"].values())
        losses = sum(item["losses"] for item in stats["currencies"].values())
        breakeven = sum(item["breakeven"] for item in stats["currencies"].values())
        win_rate = (
            wins / (wins + losses) * 100
            if wins + losses else None
        )
        win_rate_display = f"{win_rate:.2f}%" if win_rate is not None else "—"
        pnl_display = (
            f"{next(iter(stats['currencies'].values()))['net_pnl']:.2f} {stats['single_currency']}"
            if stats["single_currency"]
            else "See currency breakdown in /dashboard"
            if stats["currencies"]
            else "No recorded P&L"
        )

        message = (
            "🐂 BULLVANTA TRADER PROFILE\n\n"
            f"👤 Name: {display_name}\n"
            f"📝 Bio: {bio or 'No bio added yet'}\n"
            f"🆔 Telegram ID: {update.effective_user.id}\n\n"
            "✏️ Edit name: /setname Your Name\n"
            "✏️ Edit bio: /setbio Your bio\n\n"
            "📊 TRADING STATISTICS\n\n"
            f"Total Trades: {total}\n"
            f"Closed Trades: {len(closed)}\n"
            f"🏆 Wins: {wins}\n"
            f"❌ Losses: {losses}\n"
            f"⚖️ Breakeven: {breakeven}\n"
            f"📈 Win Rate: {win_rate_display}\n"
            f"💰 Total P&L: {pnl_display}"
        )

        await clean_command_reply(
            update,
            context,
            message
        )


    except Exception as error:

        print("PROFILE ERROR:", str(error))

        await update.message.reply_text(
            "❌ Could not load your profile."
        )


# ==========================================================
# EDIT TRADER DISPLAY NAME
# Usage: /setname Your Name
# ==========================================================

async def set_display_name(update: Update, context: ContextTypes.DEFAULT_TYPE):

    try:
        user_id = register_user(update.effective_user)
        display_name = " ".join(context.args).strip()

        if not display_name:
            await clean_command_reply(
                update,
                context,
                "Please enter a name. Example: /setname Dominik"
            )
            return

        if len(display_name) > 40:
            await clean_command_reply(
                update,
                context,
                "Your display name must be 40 characters or fewer."
            )
            return

        supabase.table("user_profiles").upsert(
            {
                "user_id": user_id,
                "display_name": display_name
            },
            on_conflict="user_id"
        ).execute()

        await clean_command_reply(
            update,
            context,
            f"✅ Your BullVanta display name is now: {display_name}\n\nUse /profile to view your profile."
        )

    except Exception as error:
        print("SET DISPLAY NAME ERROR:", repr(error))
        await update.effective_message.reply_text(
            "❌ Could not update your display name."
        )


# ==========================================================
# EDIT TRADER BIO
# Usage: /setbio Your bio
# ==========================================================

async def set_bio(update: Update, context: ContextTypes.DEFAULT_TYPE):

    try:
        user_id = register_user(update.effective_user)
        bio = " ".join(context.args).strip()

        if not bio:
            await clean_command_reply(
                update,
                context,
                "Please enter a bio. Example: /setbio Swing trader focused on discipline."
            )
            return

        if len(bio) > 160:
            await clean_command_reply(
                update,
                context,
                "Your bio must be 160 characters or fewer."
            )
            return

        supabase.table("user_profiles").upsert(
            {
                "user_id": user_id,
                "bio": bio
            },
            on_conflict="user_id"
        ).execute()

        await clean_command_reply(
            update,
            context,
            "✅ Your BullVanta bio has been updated.\n\nUse /profile to view your profile."
        )

    except Exception as error:
        print("SET BIO ERROR:", repr(error))
        await update.effective_message.reply_text(
            "❌ Could not update your bio."
        )


# ==========================================================
# TRADE HISTORY
# ==========================================================

async def history(update: Update, context: ContextTypes.DEFAULT_TYPE):

    try:

        user_id = register_user(update.effective_user)

        result = (
            supabase.table("trades")
            .select("*")
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .limit(5)
            .execute()
        )

        trades = result.data or []

        if not trades:

            await update.effective_message.reply_text(
                "🐂 YOUR JOURNAL IS EMPTY.\\n\\nUse Add Trade or Screenshot to record your first trade.",
                reply_markup=main_menu_keyboard()
            )

            return

        message = "🐂 YOUR RECENT TRADES\n\n"

        for index, trade in enumerate(trades, start=1):

            message += (
                f"{index}. {trade.get('symbol', 'Unknown')}\n"
                f"Direction: {trade.get('direction', 'Unknown').upper()}\n"
                f"Status: {trade.get('trade_status', 'Unknown').upper()}\n"
                f"Outcome: {trade.get('outcome') or 'Pending'}\n"
                f"P&L: {trade.get('pnl_amount') or 0}\n"
                "--------------------------\n"
            )

        await update.effective_message.reply_text(
            message,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🏠 Main Menu", callback_data="menu:home")
            ]])
        )

    except Exception as error:

        print("HISTORY ERROR:", str(error))

        await update.effective_message.reply_text(
            "❌ Could not load your trade history."
        )


# ==========================================================
# USER TRADE DELETION
# USERS CAN DELETE ONLY THEIR OWN TRADES
# ==========================================================

async def delete_my_trade(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    try:

        user_id = register_user(update.effective_user)

        result = (
            supabase.table("trades")
            .select("id,symbol,direction,trade_status,pnl_amount,created_at")
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .limit(10)
            .execute()
        )

        trades = result.data or []

        if not trades:

            await update.message.reply_text(
                "🐂 YOU HAVE NO TRADES TO DELETE."
            )

            return

        message = (
            "🗑️ YOUR TRADE HISTORY\n\n"
            "Select the trade you want to delete.\n"
            "You can only delete your own trades."
        )

        keyboard = []

        for trade in trades:

            label = (
                f"{trade.get('symbol', 'Unknown')} | "
                f"{trade.get('direction', 'Unknown').upper()} | "
                f"{trade.get('pnl_amount') or 0}"
            )

            keyboard.append([
                InlineKeyboardButton(
                    label,
                    callback_data=f"user_del:{trade['id']}"
                )
            ])

        await update.message.reply_text(
            message,
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    except Exception as error:

        print("USER DELETE LIST ERROR:", str(error))

        await update.message.reply_text(
            "❌ Could not load your trades for deletion."
        )


# ==========================================================
# USER TRADE DELETION CALLBACK
# ==========================================================

async def user_delete_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    query = update.callback_query

    await query.answer()

    user_id = register_user(query.from_user)

    data = query.data

    # SELECT A TRADE TO DELETE
    if data.startswith("user_del:"):

        trade_id = data.split(":", 1)[1]

        result = (
            supabase.table("trades")
            .select("id,symbol,direction,pnl_amount")
            .eq("id", trade_id)
            .eq("user_id", user_id)
            .limit(1)
            .execute()
        )

        if not result.data:

            await query.edit_message_text(
                "⛔ Trade not found or it does not belong to you."
            )

            return

        trade = result.data[0]

        context.user_data["user_pending_delete"] = trade_id

        keyboard = [[
            InlineKeyboardButton(
                "🗑️ CONFIRM DELETE",
                callback_data=f"user_del_confirm:{trade_id}"
            ),
            InlineKeyboardButton(
                "CANCEL",
                callback_data="user_del_cancel"
            )
        ]]

        await query.edit_message_text(
            "⚠️ DELETE YOUR TRADE?\n\n"
            f"Symbol: {trade.get('symbol')}\n"
            f"Direction: {trade.get('direction')}\n"
            f"P&L: {trade.get('pnl_amount') or 0}\n\n"
            "This action cannot be undone.",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

        return

    # CANCEL USER DELETION
    if data == "user_del_cancel":

        context.user_data.pop("user_pending_delete", None)

        await query.edit_message_text(
            "❌ DELETION CANCELLED.\n\n"
            "Your trade remains in your history."
        )

        return

    # CONFIRM USER DELETION
    if data.startswith("user_del_confirm:"):

        trade_id = data.split(":", 1)[1]

        if context.user_data.get("user_pending_delete") != trade_id:

            await query.edit_message_text(
                "⚠️ This deletion request has expired."
            )

            return

        result = (
            supabase.table("trades")
            .delete()
            .eq("id", trade_id)
            .eq("user_id", user_id)
            .execute()
        )

        context.user_data.pop("user_pending_delete", None)

        if not result.data:

            await query.edit_message_text(
                "❌ Trade could not be deleted or was not found."
            )

            return

        await query.edit_message_text(
            "✅ TRADE DELETED SUCCESSFULLY!\n\n"
            "🐂 Your trade history has been updated."
        )

        return


# ==========================================================
# ADMIN CONFIGURATION
# ==========================================================

def is_admin(update):

    return (
        update.effective_user
        and update.effective_user.id in ADMIN_IDS
    )


# ==========================================================
# ADMIN HOME
# ==========================================================

async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if not is_admin(update):

        await update.message.reply_text(
            "⛔ ADMIN ACCESS DENIED."
        )

        return

    await update.message.reply_text(
        "🐂 BULLVANTA ADMIN PANEL\n\n"
        "AVAILABLE COMMANDS:\n\n"
        "/admin_history - View recent trades\n"
        "/delete_trade ID - Delete one trade\n"
        "/delete_all_history - Delete all trades\n\n"
        "⚠️ Deletion is permanent."
    )


# ==========================================================
# ADMIN TRADE HISTORY
# ==========================================================

async def admin_history(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    if not is_admin(update):

        await update.message.reply_text(
            "⛔ ADMIN ACCESS DENIED."
        )

        return

    try:

        result = (
            supabase.table("trades")
            .select(
                "id,user_id,symbol,direction,trade_status,pnl_amount,created_at"
            )
            .order("created_at", desc=True)
            .limit(20)
            .execute()
        )

        trades = result.data or []

        if not trades:

            await update.message.reply_text(
                "🐂 NO TRADES FOUND."
            )

            return

        message = (
            "🐂 BULLVANTA ADMIN — RECENT TRADES\n\n"
        )

        for index, trade in enumerate(trades, start=1):

            message += (
                f"{index}. {trade.get('symbol', 'Unknown')}\n"
                f"Direction: {trade.get('direction', 'Unknown')}\n"
                f"Status: {trade.get('trade_status', 'Unknown')}\n"
                f"P&L: {trade.get('pnl_amount') or 0}\n"
                f"Trade ID: {trade.get('id')}\n"
                "--------------------------\n"
            )

        message += "\nUse:\n/delete_trade TRADE_ID"

        await update.message.reply_text(message)

    except Exception as error:

        print("ADMIN HISTORY ERROR:", str(error))

        await update.message.reply_text(
            "❌ Could not load admin history."
        )


# ==========================================================
# DELETE ONE TRADE - ADMIN
# ==========================================================

async def delete_trade(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    if not is_admin(update):

        await update.message.reply_text(
            "⛔ ADMIN ACCESS DENIED."
        )

        return

    if not context.args:

        await update.message.reply_text(
            "USAGE:\n/delete_trade TRADE_ID"
        )

        return

    trade_id = context.args[0].strip()

    try:

        result = (
            supabase.table("trades")
            .select("id,symbol")
            .eq("id", trade_id)
            .limit(1)
            .execute()
        )

        if not result.data:

            await update.message.reply_text(
                "❌ TRADE NOT FOUND."
            )

            return

        trade = result.data[0]

        context.user_data["admin_pending_delete"] = trade_id

        keyboard = [[
            InlineKeyboardButton(
                "🗑️ CONFIRM DELETE",
                callback_data="admin_delete_trade_confirm"
            ),
            InlineKeyboardButton(
                "CANCEL",
                callback_data="admin_delete_cancel"
            )
        ]]

        await update.message.reply_text(
            "⚠️ DELETE TRADE?\n\n"
            f"Symbol: {trade.get('symbol')}\n"
            f"Trade ID: {trade_id}\n\n"
            "This action cannot be undone.",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    except Exception as error:

        print("ADMIN DELETE ERROR:", str(error))

        await update.message.reply_text(
            "❌ Could not prepare trade deletion."
        )


# ==========================================================
# DELETE ALL HISTORY - ADMIN
# ==========================================================

async def delete_all_history(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    if not is_admin(update):

        await update.message.reply_text(
            "⛔ ADMIN ACCESS DENIED."
        )

        return

    try:

        result = (
            supabase.table("trades")
            .select("id")
            .limit(1000)
            .execute()
        )

        total = len(result.data or [])

        if total == 0:

            await update.message.reply_text(
                "🐂 THERE ARE NO TRADES TO DELETE."
            )

            return

        context.user_data["admin_pending_delete_all"] = True

        keyboard = [[
            InlineKeyboardButton(
                "⚠️ CONFIRM DELETE ALL",
                callback_data="admin_delete_all_confirm"
            ),
            InlineKeyboardButton(
                "CANCEL",
                callback_data="admin_delete_all_cancel"
            )
        ]]

        await update.message.reply_text(
            "🚨 DELETE ALL TRADE HISTORY?\n\n"
            f"Trades found: {total}\n\n"
            "This will permanently remove the selected trade history.",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    except Exception as error:

        print("ADMIN DELETE ALL ERROR:", str(error))

        await update.message.reply_text(
            "❌ Could not prepare history deletion."
        )


# ==========================================================
# ADMIN DELETE CONFIRMATION CALLBACK
# ==========================================================

async def admin_delete_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    query = update.callback_query

    if query.from_user.id not in ADMIN_IDS:

        await query.answer(
            "⛔ ADMIN ACCESS DENIED.",
            show_alert=True
        )

        return

    await query.answer()

    data = query.data

    # CANCEL SINGLE TRADE DELETION
    if data == "admin_delete_cancel":

        context.user_data.pop("admin_pending_delete", None)

        await query.edit_message_text(
            "❌ DELETION CANCELLED.\n\n"
            "The trade remains in BullVanta."
        )

        return

    # CONFIRM SINGLE TRADE DELETION
    if data == "admin_delete_trade_confirm":

        trade_id = context.user_data.get(
            "admin_pending_delete"
        )

        if not trade_id:

            await query.edit_message_text(
                "⚠️ NO PENDING DELETION FOUND."
            )

            return

        try:

            result = (
                supabase.table("trades")
                .delete()
                .eq("id", trade_id)
                .execute()
            )

            context.user_data.pop(
                "admin_pending_delete",
                None
            )

            if not result.data:

                await query.edit_message_text(
                    "❌ TRADE NOT FOUND OR COULD NOT BE DELETED."
                )

                return

            await query.edit_message_text(
                "✅ TRADE DELETED SUCCESSFULLY!\n\n"
                f"Trade ID:\n{trade_id}"
            )

        except Exception as error:

            print("ADMIN DELETE CONFIRM ERROR:", str(error))

            await query.edit_message_text(
                "❌ TRADE DELETION FAILED."
            )

        return

    # CANCEL ALL HISTORY DELETION
    if data == "admin_delete_all_cancel":

        context.user_data.pop(
            "admin_pending_delete_all",
            None
        )

        await query.edit_message_text(
            "❌ DELETE ALL CANCELLED.\n\n"
            "Your trade history remains unchanged."
        )

        return

    # CONFIRM ALL HISTORY DELETION
    if data == "admin_delete_all_confirm":

        if not context.user_data.get(
            "admin_pending_delete_all"
        ):

            await query.edit_message_text(
                "⚠️ NO PENDING DELETE-ALL REQUEST FOUND."
            )

            return

        try:

            # FETCH TRADE IDS
            result = (
                supabase.table("trades")
                .select("id")
                .limit(1000)
                .execute()
            )

            trade_ids = [
                trade["id"]
                for trade in (result.data or [])
            ]

            deleted_count = 0

            # DELETE EACH TRADE BY ID
            for trade_id in trade_ids:

                delete_result = (
                    supabase.table("trades")
                    .delete()
                    .eq("id", trade_id)
                    .execute()
                )

                if delete_result.data:
                    deleted_count += len(delete_result.data)

            context.user_data.pop(
                "admin_pending_delete_all",
                None
            )

            await query.edit_message_text(
                "✅ TRADE HISTORY DELETION COMPLETED!\n\n"
                f"Deleted trades: {deleted_count}\n\n"
                "🐂 BullVanta history has been updated."
            )

        except Exception as error:

            print("ADMIN DELETE ALL CONFIRM ERROR:", str(error))

            await query.edit_message_text(
                "❌ COULD NOT COMPLETE HISTORY DELETION.\n\n"
                "Check the Colab output for the error."
            )

        return


print("🐂 BULLVANTA PART 4 LOADED")



# ==========================================================
# 🐂 BULLVANTA CELL 10 - PART 6
# AUTOMATIC MESSAGE CLEANUP SYSTEM
# ==========================================================

async def clean_command_reply(update, context, message, **kwargs):

    chat = update.effective_chat
    user = update.effective_user
    command_message = update.effective_message

    if not chat or not user:
        return None

    # FIND PREVIOUS MESSAGES
    try:
        previous = (
            supabase.table("active_messages")
            .select("message_id, command_message_id")
            .eq("telegram_user_id", user.id)
            .eq("chat_id", chat.id)
            .limit(1)
            .execute()
        )

        if previous.data:

            old = previous.data[0]

            old_ids = {
                old.get("message_id"),
                old.get("command_message_id")
            }

            for old_id in old_ids:

                if not old_id:
                    continue

                if command_message and old_id == command_message.message_id:
                    continue

                try:
                    await context.bot.delete_message(
                        chat_id=chat.id,
                        message_id=old_id
                    )

                except Exception as error:
                    print("OLD MESSAGE CLEANUP:", error)

    except Exception as error:
        print("MESSAGE LOOKUP ERROR:", error)

    # SEND NEW RESPONSE
    sent_message = await context.bot.send_message(
        chat_id=chat.id,
        text=message,
        **kwargs
    )

    # SAVE NEW MESSAGE IDs
    try:

        supabase.table("active_messages").upsert(
            {
                "telegram_user_id": user.id,
                "chat_id": chat.id,
                "message_id": sent_message.message_id,
                "command_message_id": (
                    command_message.message_id
                    if command_message else None
                ),
                "updated_at": datetime.now().isoformat()
            },
            on_conflict="telegram_user_id,chat_id"
        ).execute()

    except Exception as error:
        print("MESSAGE TRACKING ERROR:", error)

    return sent_message


print("🐂 BULLVANTA PART 6 LOADED")





# ==========================================================
# BULLVANTA CELL 10 - PART 5
# TELEGRAM MENU, HANDLERS AND BOT STARTUP
# ==========================================================

from telegram import BotCommandScopeDefault

# ==========================================================
# START BOT
# ==========================================================



# ==========================================================
# COMMUNITY TRADE CALLS
# ==========================================================


async def calls_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Single organised entry point for community trade calls."""
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📡 Browse Active Calls", callback_data="call_menu:browse")],
        [InlineKeyboardButton("➕ Publish a Trade Call", callback_data="call_menu:publish")],
        [InlineKeyboardButton("👤 My Calls", callback_data="call_menu:mine"),
         InlineKeyboardButton("📚 Call History", callback_data="call_menu:history")]
    ])
    text = (
        "🐂 BULLVANTA COMMUNITY CALLS\n\n"
        "Your central trade-call control centre.\n"
        "Browse setups, publish a call, manage your calls or review past results."
    )
    await update.effective_message.reply_text(text, reply_markup=keyboard)


async def post_trade_call(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Publish a member's trade setup to the BullVanta community feed."""
    try:
        args = context.args or []
        if len(args) < 6:
            await update.message.reply_text(
                "🐂 POST A TRADE CALL\n\n"
                "Format:\n/postcall SYMBOL BUY/SELL TIMEFRAME ENTRY STOP TARGET [analysis]\n\n"
                "Example:\n/postcall XAUUSD BUY 4H 2650 2635 2690 Daily trend aligned"
            )
            return

        symbol = args[0].upper()
        direction = args[1].lower()
        timeframe = args[2].upper()
        if direction not in ("buy", "sell"):
            await update.message.reply_text("Direction must be BUY or SELL.")
            return

        entry, stop, target = [clean_number(x) for x in args[3:6]]
        if any(x is None for x in (entry, stop, target)):
            await update.message.reply_text("Entry, stop loss and target must be valid numbers.")
            return

        analysis = " ".join(args[6:]).strip()[:1000] or None
        user_id = register_user(update.effective_user)
        result = supabase.table("trade_calls").insert({
            "user_id": user_id,
            "symbol": symbol,
            "direction": direction,
            "timeframe": timeframe,
            "entry_price": entry,
            "stop_loss": stop,
            "take_profit": target,
            "analysis": analysis,
            "status": "active"
        }).execute()

        if not result.data:
            raise Exception("Trade call was not returned after saving.")

        call_id = result.data[0].get("id", "unknown")
        await update.message.reply_text(
            "✅ TRADE CALL PUBLISHED!\n\n"
            f"Call ID: {call_id}\n"
            f"📊 {symbol} | {direction.upper()} | {timeframe}\n"
            f"Entry: {entry}\nStop loss: {stop}\nTarget: {target}\n"
            + (f"Analysis: {analysis}\n" if analysis else "")
            + "\nMembers can view it using /tradecalls."
        )
    except Exception as error:
        print("POST TRADE CALL ERROR:", repr(error))
        await update.message.reply_text("❌ Could not publish the trade call. Please try again.")


async def trade_calls(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show each active community trade call as its own clean card."""
    try:
        result = (
            supabase.table("trade_calls").select("*")
            .eq("status", "active").order("created_at", desc=True)
            .limit(10).execute()
        )
        calls = result.data or []
        if not calls:
            await update.message.reply_text(
                "🐂 BULLVANTA TRADE CALLS\n\nNo active community calls yet.\n"
                "Be the first to share a setup with /postcall."
            )
            return
        await update.message.reply_text(
            f"🐂 BULLVANTA COMMUNITY TRADE CALLS\nShowing {len(calls)} active call(s)."
        )
        for call in calls:
            call_id = call.get("id")
            card = (
                f"🐂 BULLVANTA TRADE CALL\n🟢 ACTIVE\n\n"
                f"📊 {call.get('symbol', 'N/A')} · {str(call.get('direction', '')).upper()}\n"
                f"⏱ Timeframe: {call.get('timeframe') or 'N/A'}\n\n"
                f"🟦 ENTRY: {call.get('entry_price') if call.get('entry_price') is not None else 'N/A'}\n"
                f"🛑 STOP LOSS: {call.get('stop_loss') if call.get('stop_loss') is not None else 'N/A'}\n"
                f"🎯 TAKE PROFIT: {call.get('take_profit') if call.get('take_profit') is not None else 'N/A'}\n\n"
                f"📝 Analysis: {call.get('analysis') or 'Not provided'}\n"
                f"🆔 Call ID: {call_id or 'N/A'}"
            )
            keyboard = InlineKeyboardMarkup([[
                InlineKeyboardButton("📋 View Trade Details", callback_data=f"call_view:{call_id}")
            ]])
            await update.message.reply_text(card, reply_markup=keyboard)
        await update.message.reply_text("➕ Publish your setup with /postcall.")
    except Exception as error:
        print("TRADE CALLS ERROR:", repr(error))
        await update.message.reply_text("❌ Could not load community trade calls.")


async def trade_call_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show call details and provide secure publisher/admin-only actions."""
    query = update.callback_query
    await query.answer()
    try:
        if query.data.startswith("call_menu:"):
            section = query.data.split(":", 1)[1]
            if section == "publish":
                context.user_data["pending_call_publish"] = True
                await query.message.reply_text(
                    "➕ PUBLISH A TRADE CALL\n\n"
                    "Reply in this format:\nSYMBOL BUY/SELL TIMEFRAME ENTRY STOP TARGET [analysis]\n\n"
                    "Example:\nXAUUSD BUY 4H 2650 2635 2690 Daily trend aligned",
                    reply_markup=ForceReply(selective=True)
                )
                return
            if section == "home":
                keyboard = InlineKeyboardMarkup([
                    [InlineKeyboardButton("📡 Browse Active Calls", callback_data="call_menu:browse")],
                    [InlineKeyboardButton("➕ Publish a Trade Call", callback_data="call_menu:publish")],
                    [InlineKeyboardButton("👤 My Calls", callback_data="call_menu:mine"),
                     InlineKeyboardButton("📚 Call History", callback_data="call_menu:history")]
                ])
                await query.message.reply_text("🐂 BULLVANTA COMMUNITY CALLS\n\nChoose an action:", reply_markup=keyboard)
                return
            requester_id = register_user(query.from_user)
            q = supabase.table("trade_calls").select("*").order("created_at", desc=True).limit(20)
            if section == "browse":
                q = q.eq("status", "active")
                heading = "📡 ACTIVE COMMUNITY CALLS"
            elif section == "mine":
                q = q.eq("user_id", requester_id)
                heading = "👤 MY TRADE CALLS"
            elif section == "history":
                heading = "📚 COMMUNITY CALL HISTORY"
            else:
                await query.answer("Unknown menu option.", show_alert=True)
                return
            rows = q.execute().data or []
            if not rows:
                await query.message.reply_text(
                    heading + "\n\nNo calls found.",
                    reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Calls Menu", callback_data="call_menu:home")]])
                )
                return
            await query.message.reply_text(heading + f"\nShowing {len(rows)} call(s).")
            for item in rows:
                cid = item.get("id")
                state = str(item.get("status", "unknown")).replace("_", " ").upper()
                card = (
                    f"🐂 BULLVANTA TRADE CALL\n📍 {state}\n\n"
                    f"📊 {item.get('symbol', 'N/A')} · {str(item.get('direction', '')).upper()}\n"
                    f"⏱ {item.get('timeframe') or 'N/A'}\n"
                    f"🟦 Entry: {item.get('entry_price') if item.get('entry_price') is not None else 'N/A'}\n"
                    f"🛑 Stop: {item.get('stop_loss') if item.get('stop_loss') is not None else 'N/A'}\n"
                    f"🎯 Target: {item.get('take_profit') if item.get('take_profit') is not None else 'N/A'}\n"
                    f"📝 {item.get('analysis') or 'No analysis provided'}"
                )
                await query.message.reply_text(
                    card,
                    reply_markup=InlineKeyboardMarkup([[
                        InlineKeyboardButton("📋 View Details & Actions", callback_data=f"call_view:{cid}")
                    ]])
                )
            await query.message.reply_text(
                "Choose another section:",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Calls Menu", callback_data="call_menu:home")]])
            )
            return

        parts = query.data.split(":")
        action = parts[0]
        if action == "call_view" and len(parts) == 2:
            call_id = parts[1]
            result = supabase.table("trade_calls").select("*").eq("id", call_id).limit(1).execute()
            rows = result.data or []
            if not rows:
                await query.message.reply_text("❌ Trade call not found.")
                return
            call = rows[0]
            requester = query.from_user
            requester_db_id = register_user(requester)
            is_manager = requester.id in ADMIN_IDS or call.get("user_id") == requester_db_id
            status = str(call.get("status", "unknown")).replace("_", " ").upper()
            details = (
                f"🐂 BULLVANTA TRADE DETAILS\n\n"
                f"📊 {call.get('symbol', 'N/A')} · {str(call.get('direction', '')).upper()}\n"
                f"⏱ Timeframe: {call.get('timeframe') or 'N/A'}\n"
                f"📍 Status: {status}\n\n"
                f"🟦 Entry: {call.get('entry_price') if call.get('entry_price') is not None else 'N/A'}\n"
                f"🛑 Stop Loss: {call.get('stop_loss') if call.get('stop_loss') is not None else 'N/A'}\n"
                f"🎯 Take Profit: {call.get('take_profit') if call.get('take_profit') is not None else 'N/A'}\n\n"
                f"📝 Analysis: {call.get('analysis') or 'Not provided'}\n🆔 Call ID: {call_id}"
            )
            buttons = []
            if is_manager and call.get("status") == "active":
                buttons = [
                    [InlineKeyboardButton("🎯 Target Hit", callback_data=f"call_status:target_hit:{call_id}"),
                     InlineKeyboardButton("🛑 Stop Loss Hit", callback_data=f"call_status:stop_loss_hit:{call_id}")],
                    [InlineKeyboardButton("🔒 Close Call", callback_data=f"call_status:closed:{call_id}")],
                    [InlineKeyboardButton("✏️ Update Call", callback_data=f"call_edit:{call_id}")]
                ]
            markup = InlineKeyboardMarkup(buttons) if buttons else None
            await query.message.reply_text(details, reply_markup=markup)
            return

        if action == "call_edit" and len(parts) == 2:
            call_id = parts[1]
            result = supabase.table("trade_calls").select("*").eq("id", call_id).limit(1).execute()
            rows = result.data or []
            if not rows:
                await query.message.reply_text("❌ Trade call not found.")
                return
            call = rows[0]
            requester = query.from_user
            requester_db_id = register_user(requester)
            if requester.id not in ADMIN_IDS and call.get("user_id") != requester_db_id:
                await query.answer("Only the publisher or admin can update this call.", show_alert=True)
                return
            if call.get("status") != "active":
                await query.answer("Only active calls can be updated.", show_alert=True)
                return
            context.user_data["pending_call_update"] = {
                "call_id": call_id,
                "chat_id": query.message.chat_id
            }
            await query.message.reply_text(
                "✏️ UPDATE TRADE CALL\n\n"
                "Reply with the new details in this order:\n"
                "SYMBOL BUY/SELL TIMEFRAME ENTRY STOP TARGET [analysis]\n\n"
                "Example:\nXAUUSD BUY 4H 2655 2640 2700 Daily trend aligned",
                reply_markup=ForceReply(selective=True)
            )
            return

        if action == "call_status" and len(parts) == 3:
            new_status, call_id = parts[1], parts[2]
            if new_status not in ("target_hit", "stop_loss_hit", "closed"):
                await query.answer("Invalid action.", show_alert=True)
                return
            result = supabase.table("trade_calls").select("*").eq("id", call_id).limit(1).execute()
            rows = result.data or []
            if not rows:
                await query.answer("Trade call not found.", show_alert=True)
                return
            call = rows[0]
            requester = query.from_user
            requester_db_id = register_user(requester)
            if requester.id not in ADMIN_IDS and call.get("user_id") != requester_db_id:
                await query.answer("Only the publisher or admin can manage this call.", show_alert=True)
                return
            if call.get("status") != "active":
                await query.answer("This call is already completed.", show_alert=True)
                return
            updated = supabase.table("trade_calls").update({
                "status": new_status,
                "updated_at": datetime.now(timezone.utc).isoformat()
            }).eq("id", call_id).execute()
            if not updated.data:
                raise Exception("No trade call row was updated.")
            status_label = new_status.replace("_", " ").upper()
            await query.message.edit_text(
                f"🐂 BULLVANTA TRADE DETAILS\n\n"
                f"📊 {call.get('symbol', 'N/A')} · {str(call.get('direction', '')).upper()}\n"
                f"📍 Status: {status_label}\n\n"
                f"🟦 Entry: {call.get('entry_price')}\n"
                f"🛑 Stop Loss: {call.get('stop_loss')}\n"
                f"🎯 Take Profit: {call.get('take_profit')}\n"
                f"🆔 Call ID: {call_id}\n\n"
                f"✅ Status updated successfully."
            )
            await query.message.reply_text(
                f"✅ CALL UPDATED: {status_label}\n"
                f"{call.get('symbol')} {str(call.get('direction', '')).upper()}\n"
                f"Call ID: {call_id}"
            )
            return
    except Exception as error:
        print("TRADE CALL BUTTON ERROR:", repr(error))
        await query.message.reply_text("❌ Could not process this trade call action.")

async def call_history(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show recent active and completed community calls."""
    try:
        result = (
            supabase.table("trade_calls").select("*")
            .order("created_at", desc=True).limit(20).execute()
        )
        calls = result.data or []
        if not calls:
            await update.message.reply_text("No trade calls have been published yet.")
            return
        lines = ["🐂 BULLVANTA TRADE CALL HISTORY", ""]
        for call in calls:
            lines.extend([
                f"🆔 {call.get('id', 'N/A')}",
                f"{call.get('symbol', 'N/A')} | {str(call.get('direction', '')).upper()} | {call.get('timeframe') or 'N/A'}",
                f"Status: {str(call.get('status', 'unknown')).replace('_', ' ').upper()}",
                "— — —"
            ])
        await update.message.reply_text("\n".join(lines))
    except Exception as error:
        print("CALL HISTORY ERROR:", repr(error))
        await update.message.reply_text("❌ Could not load trade call history.")


async def _get_manageable_call(update, call_id):
    """Return a call only when the requester owns it or is the admin."""
    if not call_id:
        await update.message.reply_text("Please provide a Call ID.")
        return None
    result = (
        supabase.table("trade_calls").select("*")
        .eq("id", call_id).limit(1).execute()
    )
    rows = result.data or []
    if not rows:
        await update.message.reply_text("❌ Trade call not found. Check the Call ID.")
        return None
    call = rows[0]
    requester = update.effective_user
    requester_db_id = register_user(requester)
    if requester.id not in ADMIN_IDS and call.get("user_id") != requester_db_id:
        await update.message.reply_text("❌ Only the call owner or BullVanta admin can manage this call.")
        return None
    return call


async def _change_call_status(update, context, new_status, status_label):
    try:
        call_id = (context.args or [None])[0]
        call = await _get_manageable_call(update, call_id)
        if not call:
            return
        if call.get("status") != "active":
            await update.message.reply_text("This call is already completed and cannot be changed.")
            return
        result = (
            supabase.table("trade_calls")
            .update({"status": new_status, "updated_at": datetime.now(timezone.utc).isoformat()})
            .eq("id", call_id).execute()
        )
        if not result.data:
            raise Exception("No trade call row was updated.")
        await update.message.reply_text(
            f"✅ CALL UPDATED: {status_label}\n"
            f"{call.get('symbol')} {str(call.get('direction', '')).upper()}\n"
            f"Call ID: {call_id}"
        )
    except Exception as error:
        print("CHANGE CALL STATUS ERROR:", repr(error))
        await update.message.reply_text("❌ Could not update this trade call.")


async def close_call(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _change_call_status(update, context, "closed", "MANUALLY CLOSED")


async def target_hit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _change_call_status(update, context, "target_hit", "TARGET HIT")


async def stop_loss_hit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _change_call_status(update, context, "stop_loss_hit", "STOP LOSS HIT")


async def update_call(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Edit an active call; only its owner or the admin may do so."""
    try:
        args = context.args or []
        if len(args) < 7:
            await update.message.reply_text(
                "Format:\n/updatecall CALL_ID SYMBOL BUY/SELL TIMEFRAME ENTRY STOP TARGET [analysis]"
            )
            return
        call_id, symbol, direction, timeframe = args[0], args[1].upper(), args[2].lower(), args[3].upper()
        if direction not in ("buy", "sell"):
            await update.message.reply_text("Direction must be BUY or SELL.")
            return
        entry, stop, target = [clean_number(x) for x in args[4:7]]
        if any(x is None for x in (entry, stop, target)):
            await update.message.reply_text("Entry, stop loss and target must be valid numbers.")
            return
        call = await _get_manageable_call(update, call_id)
        if not call:
            return
        if call.get("status") != "active":
            await update.message.reply_text("Only active calls can be updated.")
            return
        analysis = " ".join(args[7:]).strip()[:1000] or None
        result = (
            supabase.table("trade_calls").update({
                "symbol": symbol, "direction": direction, "timeframe": timeframe,
                "entry_price": entry, "stop_loss": stop, "take_profit": target,
                "analysis": analysis, "updated_at": datetime.now(timezone.utc).isoformat()
            }).eq("id", call_id).execute()
        )
        if not result.data:
            raise Exception("No trade call row was updated.")
        await update.message.reply_text(f"✅ Trade call updated successfully.\nCall ID: {call_id}")
    except Exception as error:
        print("UPDATE CALL ERROR:", repr(error))
        await update.message.reply_text("❌ Could not update this trade call.")





async def menu_text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle trade-review edits, call-update replies and menu labels."""
    pending_trade = context.user_data.get("pending_trade")
    edit_field = context.user_data.get("pending_trade_edit_field")
    if edit_field and pending_trade:
        if pending_trade.get("telegram_user_id") != update.effective_user.id:
            await update.message.reply_text("⛔ This trade review does not belong to you.")
            return
        if pending_trade.get("telegram_chat_id") != update.effective_chat.id:
            await update.message.reply_text("Please edit the trade in the chat where you uploaded it.")
            return
        raw_value = (update.message.text or "").strip()
        if edit_field == "symbol":
            value = raw_value.upper()
            if not re.fullmatch(r"[A-Z0-9._-]{2,20}", value):
                await update.message.reply_text("Please enter a valid symbol, such as XAUUSD or BTCUSDT.")
                return
        elif edit_field == "direction":
            value = raw_value.lower()
            if value not in ("buy", "sell", "long", "short"):
                await update.message.reply_text("Please enter BUY or SELL.")
                return
            value = {"long": "buy", "short": "sell"}.get(value, value)
        elif edit_field in {"entry_price", "exit_price", "pnl_amount"}:
            if raw_value.lower() in {"clear", "none", "n/a"} and edit_field in {"exit_price", "pnl_amount"}:
                value = None
            else:
                value = clean_number(raw_value)
                if value is None or (edit_field != "pnl_amount" and value <= 0):
                    await update.message.reply_text(
                        "Please enter a valid number. Entry and exit prices must be greater than zero. "
                        "For optional exit/P&L values, send CLEAR to remove them."
                    )
                    return
        else:
            context.user_data.pop("pending_trade_edit_field", None)
            await update.message.reply_text("That field cannot be edited.")
            return

        pending_trade[edit_field] = value
        if edit_field == "pnl_amount" and pending_trade.get("trade_status") == "closed":
            pending_trade["outcome"] = (
                "win" if value is not None and value > 0
                else "loss" if value is not None and value < 0
                else "breakeven" if value is not None else None
            )
        context.user_data.pop("pending_trade_edit_field", None)
        entry, exit_price, pnl = (
            pending_trade.get("entry_price"),
            pending_trade.get("exit_price"),
            pending_trade.get("pnl_amount")
        )
        preview = (
            "🐂 BULLVANTA TRADE REVIEW\n\n"
            f"📊 Symbol: {pending_trade.get('symbol') or 'Not detected'}\n"
            f"📈 Direction: {pending_trade.get('direction', 'Not detected').upper()}\n"
            f"📍 Entry Price: {entry if entry is not None else 'Not detected'}\n"
            f"🎯 Exit Price: {exit_price if exit_price is not None else 'Not detected'}\n"
            f"💰 Profit/Loss: {pnl if pnl is not None else 'Not detected'}\n"
            f"📌 Status: {pending_trade.get('trade_status', 'open').upper()}\n\n"
            "Review the details, make more edits, or confirm."
        )
        edit_rows = [
            [InlineKeyboardButton("✏️ Symbol", callback_data="edit_trade_field:symbol"),
             InlineKeyboardButton("✏️ Direction", callback_data="edit_trade_field:direction")],
            [InlineKeyboardButton("✏️ Entry", callback_data="edit_trade_field:entry_price"),
             InlineKeyboardButton("✏️ Exit", callback_data="edit_trade_field:exit_price"),
             InlineKeyboardButton("✏️ P/L", callback_data="edit_trade_field:pnl_amount")],
        ]
        if pending_trade.get("needs_status_confirmation"):
            keyboard = [
                [InlineKeyboardButton("🟢 OPEN", callback_data="status_open"),
                 InlineKeyboardButton("🔒 CLOSED", callback_data="status_closed")],
                *edit_rows,
                [InlineKeyboardButton("❌ CANCEL", callback_data="cancel_trade")],
            ]
            preview += "\\n\\n⚠️ Choose whether this trade is OPEN or CLOSED before confirming."
        else:
            keyboard = [
                *edit_rows,
                [InlineKeyboardButton("✅ CONFIRM", callback_data="confirm_trade"),
                 InlineKeyboardButton("❌ CANCEL", callback_data="cancel_trade")],
            ]
        review_message = await update.message.reply_text(
            preview, reply_markup=InlineKeyboardMarkup(keyboard)
        )
        pending_trade["confirmation_message_id"] = review_message.message_id
        return

    if context.user_data.get("pending_call_publish"):
        values = (update.message.text or "").strip().split()
        if len(values) < 6:
            await update.message.reply_text("⚠️ Send: SYMBOL BUY/SELL TIMEFRAME ENTRY STOP TARGET [analysis]")
            return
        symbol, direction, timeframe = values[0].upper(), values[1].lower(), values[2].upper()
        if direction not in ("buy", "sell"):
            await update.message.reply_text("Direction must be BUY or SELL.")
            return
        entry, stop, target = [clean_number(v) for v in values[3:6]]
        if any(v is None for v in (entry, stop, target)):
            await update.message.reply_text("Entry, stop loss and target must be valid numbers.")
            return
        try:
            user_id = register_user(update.effective_user)
            analysis = " ".join(values[6:]).strip()[:1000] or None
            saved = supabase.table("trade_calls").insert({
                "user_id": user_id, "symbol": symbol, "direction": direction,
                "timeframe": timeframe, "entry_price": entry, "stop_loss": stop,
                "take_profit": target, "analysis": analysis, "status": "active"
            }).execute()
            if not saved.data:
                raise Exception("Insert returned no row.")
            context.user_data.pop("pending_call_publish", None)
            call_id = saved.data[0].get("id")
            await update.message.reply_text(
                f"✅ TRADE CALL PUBLISHED\n\n{symbol} · {direction.upper()} · {timeframe}\n"
                f"Entry: {entry} | Stop: {stop} | Target: {target}\nCall ID: {call_id}",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("📡 Browse Active Calls", callback_data="call_menu:browse")],
                    [InlineKeyboardButton("🏠 Calls Menu", callback_data="call_menu:home")]
                ])
            )
        except Exception as error:
            print("CALL MENU PUBLISH ERROR:", repr(error))
            await update.message.reply_text("❌ Could not publish the call. Please try again.")
        return

    pending_update = context.user_data.get("pending_call_update")
    if pending_update:
        if update.effective_chat.id != pending_update.get("chat_id"):
            await update.message.reply_text("Please complete the trade-call update in the chat where you started it.")
            return
        values = (update.message.text or "").strip().split()
        if len(values) < 7:
            await update.message.reply_text(
                "⚠️ Not enough details. Send: SYMBOL BUY/SELL TIMEFRAME ENTRY STOP TARGET [analysis]"
            )
            return
        symbol, direction, timeframe = values[0].upper(), values[1].lower(), values[2].upper()
        if direction not in ("buy", "sell"):
            await update.message.reply_text("Direction must be BUY or SELL. Please try again.")
            return
        entry, stop, target = [clean_number(v) for v in values[3:6]]
        if any(v is None for v in (entry, stop, target)):
            await update.message.reply_text("Entry, stop loss and target must be valid numbers. Please try again.")
            return
        call_id = pending_update["call_id"]
        try:
            result = supabase.table("trade_calls").update({
                "symbol": symbol,
                "direction": direction,
                "timeframe": timeframe,
                "entry_price": entry,
                "stop_loss": stop,
                "take_profit": target,
                "analysis": " ".join(values[6:]) or None,
                "updated_at": datetime.now(timezone.utc).isoformat()
            }).eq("id", call_id).eq("status", "active").execute()
            if not result.data:
                raise Exception("No active call row was updated.")
            context.user_data.pop("pending_call_update", None)
            await update.message.reply_text(
                f"✅ TRADE CALL UPDATED\n"
                f"{symbol} {direction.upper()} · {timeframe}\n"
                f"Entry: {entry} | Stop: {stop} | Target: {target}\n"
                f"Call ID: {call_id}"
            )
        except Exception as error:
            print("INLINE CALL UPDATE ERROR:", repr(error))
            await update.message.reply_text("❌ Could not update this trade call. Your previous call details are unchanged.")
        return

    if context.user_data.get("pending_manual_trade"):
        await save_manual_trade_message(update, context)
        return

    text = (update.message.text or "").strip().lower()

    if "dashboard" in text:
        await dashboard(update, context)
        return

    if "my profile" in text:
        await profile(update, context)
        return

    if text == "help" or text.endswith(" help"):
        await help_command(update, context)
        return


BULLVANTA_APP = None

async def start_bot():
    global BULLVANTA_APP

    if BULLVANTA_APP is not None:
        raise RuntimeError("BullVanta is already started.")

    application = (
        Application.builder()
        .token(BOT_TOKEN)
        .build()
    )
    BULLVANTA_APP = application

    # PUBLIC TELEGRAM MENU — CORE JOURNAL ACTIONS
    public_commands = [
        BotCommand("start", "Open the main menu"),
        BotCommand("dashboard", "View trading performance"),
        BotCommand("addtrade", "Record a trade manually"),
        BotCommand("upload", "Upload a trading screenshot"),
        BotCommand("import", "Import a broker report"),
        BotCommand("history", "View recent trades"),
        BotCommand("calendar", "View trading activity"),
        BotCommand("profile", "View your trader profile"),
        BotCommand("help", "Help and instructions"),
        BotCommand("setname", "Edit your display name"),
        BotCommand("setbio", "Edit your trader bio"),
        BotCommand("delete_my_trade", "Delete one of your trades"),
    ]

    # ADMIN TELEGRAM MENU
    admin_commands = [
        BotCommand("admin", "Open admin panel"),
        BotCommand("admin_history", "View all trade history"),
        BotCommand("delete_trade", "Delete a trade by ID"),
        BotCommand("delete_all_history", "Delete all trade history"),
    ]

    # PUBLIC COMMAND HANDLERS
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("profile", profile))
    application.add_handler(CommandHandler("dashboard", dashboard))
    application.add_handler(CommandHandler("calendar", calendar_command))
    application.add_handler(CommandHandler("addtrade", add_trade_command))
    application.add_handler(CommandHandler("card", generate_trade_card))
    application.add_handler(CallbackQueryHandler(journal_callback, pattern=r"^journal:"))
    application.add_handler(CommandHandler("statistics", profile))
    application.add_handler(CommandHandler("setname", set_display_name))
    application.add_handler(CommandHandler("setbio", set_bio))
    application.add_handler(CommandHandler("history", history))
    application.add_handler(CommandHandler("upload", upload_command))
    application.add_handler(CommandHandler("import", import_trade_report_command))
    application.add_handler(CommandHandler("delete_my_trade", delete_my_trade))

    # ADMIN COMMAND HANDLERS
    application.add_handler(CommandHandler("admin", admin))
    application.add_handler(CommandHandler("admin_history", admin_history))
    application.add_handler(CommandHandler("delete_trade", delete_trade))
    application.add_handler(CommandHandler("delete_all_history", delete_all_history))

    # INLINE MAIN-MENU NAVIGATION
    application.add_handler(
        CallbackQueryHandler(menu_callback, pattern=r"^menu:(home|dashboard|history|profile|addtrade|upload|import|calendar|help)$")
    )

    # REPLY KEYBOARD TEXT HANDLERS
    application.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, menu_text_handler)
    )

    # PHOTO, DOCUMENT AND CALLBACK HANDLERS
    application.add_handler(MessageHandler(filters.PHOTO, receive_photo))
    application.add_handler(MessageHandler(filters.Document.ALL, receive_report_document))
    application.add_handler(
        CallbackQueryHandler(
            report_import_callback,
            pattern=r"^import_report_(confirm|cancel)$"
        )
    )
    application.add_handler(
        CallbackQueryHandler(user_delete_callback, pattern=r"^user_del")
    )
    application.add_handler(
        CallbackQueryHandler(admin_delete_callback, pattern=r"^admin_delete_")
    )
    application.add_handler(
        CallbackQueryHandler(
            button_handler,
            pattern=r"^(confirm_trade|cancel_trade|status_open|status_closed|edit_trade_field:(symbol|direction|entry_price|exit_price|pnl_amount))$"
        )
    )

    try:
        await application.initialize()

        await application.bot.set_my_commands(
            public_commands,
            scope=BotCommandScopeDefault()
        )
        for admin_id in ADMIN_IDS:
            await application.bot.set_my_commands(
                admin_commands,
                scope=BotCommandScopeChat(chat_id=admin_id)
            )

        await application.start()
        await application.updater.start_polling()

        print("🐂 BULLVANTA IS RUNNING!")
        print("PUBLIC TELEGRAM MENU REGISTERED!")
        print("ADMIN TELEGRAM MENU REGISTERED!")

    except Exception:
        try:
            if application.updater.running:
                await application.updater.stop()
            if application.running:
                await application.stop()
            await application.shutdown()
        finally:
            BULLVANTA_APP = None
        raise


async def stop_bot():
    global BULLVANTA_APP

    application = BULLVANTA_APP
    if application is None:
        return

    try:
        if application.updater is not None and application.updater.running:
            await application.updater.stop()

        if application.running:
            await application.stop()

        await application.shutdown()
        print("🐂 BULLVANTA STOPPED CLEANLY.")

    finally:
        BULLVANTA_APP = None


# Startup is controlled by the Colab launcher/updater cell.
