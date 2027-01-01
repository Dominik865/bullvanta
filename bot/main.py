"""BullVanta Telegram bot entry point."""
import logging
from telegram.ext import Application, CallbackQueryHandler, CommandHandler
from bot.config import get_settings
from bot.handlers.start import start_command, help_command, id_command, menu_callback
from bot.handlers.admin import admin_command

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


def build_application() -> Application:
    settings = get_settings()
    settings.validate_runtime()
    app = Application.builder().token(settings.telegram_bot_token).build()
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("id", id_command))
    app.add_handler(CommandHandler("admin", admin_command))
    app.add_handler(CallbackQueryHandler(menu_callback))
    return app


def main() -> None:
    logger.info("Starting BullVanta bot in %s mode", get_settings().app_env)
    build_application().run_polling(allowed_updates=["message", "callback_query"])


if __name__ == "__main__":
    main()
