"""Validated environment configuration for BullVanta."""
from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    telegram_bot_token: str = Field(default="", validation_alias="TELEGRAM_BOT_TOKEN")
    supabase_url: str = Field(default="", validation_alias="SUPABASE_URL")
    supabase_secret_key: str = Field(default="", validation_alias="SUPABASE_SECRET_KEY")
    admin_telegram_ids: str = Field(default="", validation_alias="ADMIN_TELEGRAM_IDS")
    app_env: str = Field(default="development", validation_alias="APP_ENV")

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def admin_ids(self) -> set[int]:
        result: set[int] = set()
        for value in self.admin_telegram_ids.split(","):
            value = value.strip()
            if value:
                try:
                    result.add(int(value))
                except ValueError as exc:
                    raise ValueError("ADMIN_TELEGRAM_IDS must contain numeric Telegram IDs.") from exc
        return result

    def validate_runtime(self) -> None:
        if not self.telegram_bot_token.strip():
            raise ValueError("Missing TELEGRAM_BOT_TOKEN. Add it to your private .env file.")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
