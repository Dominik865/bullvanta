"""BullVanta Telegram bot entry point."""
import logging

from telegram.ext import (
    Application, CallbackQueryHandler, CommandHandler, ConversationHandler,
    MessageHandler, filters,
)

from bot.config import get_settings
from bot.handlers.start import start_command, help_command, id_command, menu_callback
from bot.handlers.admin import admin_command, admin_users_command, admin_trades_command
from bot.handlers.trades import (
    SYMBOL, SIDE, ENTRY, QUANTITY, RISK,
    add_trade_start, symbol_step, side_step, entry_step, quantity_step, risk_step,
    cancel_trade, show_journal, show_statistics, close_trade_start, close_pick,
    close_price, note_command, delete_trade_start, delete_pick, delete_confirm,
    delete_cancel, export_trades_command, calendar_command,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def build_application() -> Application:
    settings = get_settings()
    settings.validate_runtime()
    app = Application.builder().token(settings.telegram_bot_token).build()

    add_trade_flow = ConversationHandler(
        entry_points=[CallbackQueryHandler(add_trade_start, pattern="^add_trade$")],
        states={
            SYMBOL: [MessageHandler(filters.TEXT & ~filters.COMMAND, symbol_step)],
            SIDE: [CallbackQueryHandler(side_step, pattern="^trade_side:(long|short)$")],
            ENTRY: [MessageHandler(filters.TEXT & ~filters.COMMAND, entry_step)],
            QUANTITY: [MessageHandler(filters.TEXT & ~filters.COMMAND, quantity_step)],
            RISK: [MessageHandler(filters.TEXT & ~filters.COMMAND, risk_step)],
        },
        fallbacks=[CommandHandler("cancel", cancel_trade)],
        allow_reentry=True,
    )
    close_trade_flow = ConversationHandler(
        entry_points=[CallbackQueryHandler(close_trade_start, pattern="^close_trade$")],
        states={
            10: [CallbackQueryHandler(close_pick, pattern="^close_pick:")],
            11: [MessageHandler(filters.TEXT & ~filters.COMMAND, close_price)],
        },
        fallbacks=[CommandHandler("cancel", cancel_trade)],
        allow_reentry=True,
    )

    app.add_handler(add_trade_flow)
    app.add_handler(close_trade_flow)
    app.add_handler(CallbackQueryHandler(delete_trade_start, pattern="^delete_trade$"))
    app.add_handler(CallbackQueryHandler(delete_pick, pattern="^delete_pick:"))
    app.add_handler(CallbackQueryHandler(delete_confirm, pattern="^delete_confirm$"))
    app.add_handler(CallbackQueryHandler(delete_cancel, pattern="^delete_cancel$"))
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("id", id_command))
    app.add_handler(CommandHandler("admin", admin_command))\n    app.add_handler(CommandHandler("admin_users", admin_users_command))\n    app.add_handler(CommandHandler("admin_trades", admin_trades_command))
    app.add_handler(CommandHandler("note", note_command))
    app.add_handler(CommandHandler("export", export_trades_command))
    app.add_handler(CommandHandler("calendar", calendar_command))
    app.add_handler(CallbackQueryHandler(menu_callback))
    return app


def main() -> None:
    logger.info("Starting BullVanta bot in %s mode", get_settings().app_env)
    build_application().run_polling(allowed_updates=["message", "callback_query"])


if __name__ == "__main__":
    main()
