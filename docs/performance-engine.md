# BullVanta performance engine

The performance module calculates realised results from each user's closed trades.

## Metrics
- Net P&L, gross profit and gross loss, grouped by account currency.
- Win rate = wins / (wins + losses); breakeven trades are reported separately.
- Average winning P&L and average losing P&L (loss average remains negative).
- Profit factor = gross profit / absolute gross loss. It is shown as unavailable when there are no recorded losses rather than displaying infinity.
- Average and net R are calculated only from the existing explicit `pnl_r` field. Missing R values are not inferred from stop distance or P&L.
- Maximum drawdown is peak-to-trough drawdown on cumulative realised P&L, starting from zero. Undated trades still count in net P&L but are excluded from the drawdown sequence because their chronological position cannot be verified. It is not account-equity drawdown.
- Monthly and yearly realised P&L are grouped by `closed_at`; trades without a close timestamp are counted as undated and excluded from period totals.

## Data integrity rules
- Open and cancelled trades do not contribute to realised performance.
- Closed trades without a numeric `pnl_amount` are excluded from monetary metrics and counted separately.
- Different currencies are never added together or converted using guessed FX rates.
- The module is pure Python and does not write to Supabase.
- No database schema, RLS policy, stored trade, or deployment setting is changed by this feature.
