"""Telegram-owned profile and trade persistence."""
from datetime import datetime, timezone
from decimal import Decimal

from database.client import get_supabase_client
from trading.calculations import calculate_gross_pnl, calculate_r_multiple


def ensure_profile(user) -> dict:
    if user is None:
        raise ValueError("A Telegram user is required.")
    client = get_supabase_client()
    payload = {
        "telegram_user_id": user.id,
        "username": user.username,
        "display_name": " ".join(x for x in [user.first_name, user.last_name] if x) or "Trader",
    }
    result = client.table("profiles").upsert(payload, on_conflict="telegram_user_id").execute()
    if not result.data:
        raise RuntimeError("Could not create or load your BullVanta profile.")
    return result.data[0]


def add_trade(user, values: dict) -> dict:
    profile = ensure_profile(user)
    payload = dict(values)
    payload["user_id"] = profile["id"]
    result = get_supabase_client().table("trades").insert(payload).execute()
    if not result.data:
        raise RuntimeError("Trade could not be saved.")
    return result.data[0]


def list_trades(user, limit: int = 20) -> list[dict]:
    profile = ensure_profile(user)
    result = (get_supabase_client().table("trades").select("*")
              .eq("user_id", profile["id"]).order("opened_at", desc=True).limit(limit).execute())
    return result.data or []


def performance_summary(user) -> dict:
    from trading.analytics import summarize_closed_trades

    trades = list_trades(user, limit=1000)
    summary = summarize_closed_trades(trades)
    return {
        "total": summary["total_pnl"],
        "closed": summary["closed"],
        "open": sum(t.get("status") == "open" for t in trades),
        "wins": summary["wins"],
        "losses": summary["losses"],
        "win_rate": float(summary["win_rate"]),
        "total_r": summary["total_r"],
        "profit_factor": summary["profit_factor"],
        "expectancy": summary["expectancy"],
        "max_drawdown": summary["max_drawdown"],
        "average_win": summary["average_win"],
        "average_loss": summary["average_loss"],
    }


def close_trade(user, trade_id: str, exit_price: Decimal) -> dict:
    if not exit_price.is_finite() or exit_price <= 0:
        raise ValueError("Exit price must be a finite number greater than zero.")
    profile = ensure_profile(user)
    client = get_supabase_client()
    found = (client.table("trades").select("*").eq("id", trade_id)
             .eq("user_id", profile["id"]).eq("status", "open").limit(1).execute())
    if not found.data:
        raise ValueError("That open trade was not found in your journal.")
    trade = found.data[0]
    pnl = calculate_gross_pnl(
        trade["side"], Decimal(str(trade["entry_price"])),
        exit_price, Decimal(str(trade["quantity"]))
    )
    risk = Decimal(str(trade["risk_amount"])) if trade.get("risk_amount") is not None else None
    update = {
        "status": "closed", "exit_price": str(exit_price),
        "closed_at": datetime.now(timezone.utc).isoformat(),
        "pnl": str(pnl),
        "r_multiple": str(calculate_r_multiple(pnl, risk)) if risk and risk > 0 else None,
    }
    result = (client.table("trades").update(update).eq("id", trade_id)
              .eq("user_id", profile["id"]).eq("status", "open").execute())
    if not result.data:
        raise RuntimeError("Trade was not closed. Please try again.")
    return result.data[0]


def update_trade_notes(user, trade_id: str, notes: str) -> dict:
    clean_notes = notes.strip()
    if len(clean_notes) > 5000:
        raise ValueError("Trade notes cannot exceed 5,000 characters.")
    profile = ensure_profile(user)
    result = (get_supabase_client().table("trades").update({"notes": clean_notes})
              .eq("id", trade_id).eq("user_id", profile["id"]).execute())
    if not result.data:
        raise ValueError("That trade was not found in your journal.")
    return result.data[0]


def delete_trade(user, trade_id: str) -> None:
    """Delete only a trade owned by the verified Telegram sender."""
    profile = ensure_profile(user)
    result = (get_supabase_client().table("trades").delete()
              .eq("id", trade_id).eq("user_id", profile["id"]).select("id").execute())
    if not result.data:
        raise ValueError("That trade was not found in your journal.")


def admin_overview() -> dict:
    """Return exact aggregate counts for the protected Telegram admin dashboard."""
    client = get_supabase_client()
    profiles = client.table("profiles").select("id", count="exact").limit(1).execute()
    trades = client.table("trades").select("id", count="exact").limit(1).execute()
    open_trades = (client.table("trades").select("id", count="exact")
                   .eq("status", "open").limit(1).execute())
    closed_trades = (client.table("trades").select("id", count="exact")
                     .eq("status", "closed").limit(1).execute())
    return {
        "profiles": profiles.count or 0,
        "trades": trades.count or 0,
        "open_trades": open_trades.count or 0,
        "closed_trades": closed_trades.count or 0,
    }

def admin_list_users(limit: int = 20) -> list[dict]:
    safe_limit = max(1, min(int(limit), 100))
    result = (get_supabase_client().table("profiles")
              .select("telegram_user_id,username,display_name,created_at")
              .order("created_at", desc=True).limit(safe_limit).execute())
    return result.data or []


def admin_recent_trades(limit: int = 20) -> list[dict]:
    safe_limit = max(1, min(int(limit), 100))
    result = (get_supabase_client().table("trades")
              .select("id,user_id,symbol,side,status,opened_at")
              .order("opened_at", desc=True).limit(safe_limit).execute())
    return result.data or []
