"""Server-side Supabase client factory."""
from functools import lru_cache
from supabase import Client, create_client
from bot.config import get_settings


@lru_cache(maxsize=1)
def get_supabase_client() -> Client:
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_secret_key:
        raise RuntimeError("SUPABASE_URL and SUPABASE_SECRET_KEY are required for database operations.")
    # The secret key bypasses RLS. Use only in this trusted server process and
    # enforce Telegram ownership/authorization in every server-side operation.
    return create_client(settings.supabase_url, settings.supabase_secret_key)
