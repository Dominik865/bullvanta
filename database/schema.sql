-- BullVanta 2.0 initial schema.
-- Apply ONLY to a newly created, empty BullVanta Supabase project after review.
-- This file has NOT been executed by the assistant.
-- Profiles support Telegram-first accounts now and optional Supabase Auth linking later.
create extension if not exists pgcrypto;

create table public.profiles (
    id uuid primary key default gen_random_uuid(),
    telegram_user_id bigint unique,
    auth_user_id uuid unique references auth.users(id) on delete set null,
    username text,
    display_name text not null default 'Trader',
    bio text not null default '',
    is_public boolean not null default false,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint profiles_identity_check check (telegram_user_id is not null or auth_user_id is not null)
);

create table public.trades (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.profiles(id) on delete cascade,
    symbol text not null check (char_length(symbol) between 1 and 30),
    side text not null check (side in ('long', 'short')),
    status text not null default 'open' check (status in ('open', 'closed', 'cancelled')),
    entry_price numeric(24, 10) not null check (entry_price > 0),
    exit_price numeric(24, 10) check (exit_price is null or exit_price > 0),
    quantity numeric(24, 10) not null check (quantity > 0),
    risk_amount numeric(24, 10) check (risk_amount is null or risk_amount > 0),
    pnl numeric(24, 10),
    r_multiple numeric(18, 6),
    opened_at timestamptz not null,
    closed_at timestamptz,
    notes text not null default '',
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint trades_close_fields_check check (status <> 'closed' or (exit_price is not null and closed_at is not null)),
    constraint trades_dates_check check (closed_at is null or closed_at >= opened_at)
);

create table public.trade_attachments (
    id uuid primary key default gen_random_uuid(),
    trade_id uuid not null references public.trades(id) on delete cascade,
    user_id uuid not null references public.profiles(id) on delete cascade,
    storage_path text not null,
    mime_type text,
    ocr_status text not null default 'pending' check (ocr_status in ('pending', 'processed', 'failed', 'confirmed')),
    extracted_data jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now()
);

create index trades_user_opened_idx on public.trades(user_id, opened_at desc);
create index trades_symbol_idx on public.trades(symbol);
create index attachments_user_idx on public.trade_attachments(user_id, created_at desc);

alter table public.profiles enable row level security;
alter table public.trades enable row level security;
alter table public.trade_attachments enable row level security;

revoke all on public.profiles, public.trades, public.trade_attachments from anon, authenticated;
grant select, insert, update on public.profiles to authenticated;
grant select, insert, update, delete on public.trades to authenticated;
grant select, insert, update, delete on public.trade_attachments to authenticated;

create policy profile_owner_select on public.profiles
for select to authenticated using (auth_user_id = (select auth.uid()));
create policy public_profiles_select on public.profiles
for select to authenticated using (is_public = true);
create policy profile_owner_insert on public.profiles
for insert to authenticated with check (auth_user_id = (select auth.uid()));
create policy profile_owner_update on public.profiles
for update to authenticated using (auth_user_id = (select auth.uid()))
with check (auth_user_id = (select auth.uid()));

create policy trades_owner_select on public.trades
for select to authenticated using (
  exists (select 1 from public.profiles p where p.id = user_id and p.auth_user_id = (select auth.uid()))
);
create policy trades_owner_insert on public.trades
for insert to authenticated with check (
  exists (select 1 from public.profiles p where p.id = user_id and p.auth_user_id = (select auth.uid()))
);
create policy trades_owner_update on public.trades
for update to authenticated using (
  exists (select 1 from public.profiles p where p.id = user_id and p.auth_user_id = (select auth.uid()))
) with check (
  exists (select 1 from public.profiles p where p.id = user_id and p.auth_user_id = (select auth.uid()))
);
create policy trades_owner_delete on public.trades
for delete to authenticated using (
  exists (select 1 from public.profiles p where p.id = user_id and p.auth_user_id = (select auth.uid()))
);

create policy attachments_owner_select on public.trade_attachments
for select to authenticated using (
  exists (select 1 from public.profiles p where p.id = user_id and p.auth_user_id = (select auth.uid()))
  and exists (select 1 from public.trades t where t.id = trade_id and t.user_id = trade_attachments.user_id)
);
create policy attachments_owner_insert on public.trade_attachments
for insert to authenticated with check (
  exists (select 1 from public.profiles p where p.id = user_id and p.auth_user_id = (select auth.uid()))
  and exists (select 1 from public.trades t where t.id = trade_id and t.user_id = trade_attachments.user_id)
);
create policy attachments_owner_update on public.trade_attachments
for update to authenticated using (
  exists (select 1 from public.profiles p where p.id = user_id and p.auth_user_id = (select auth.uid()))
  and exists (select 1 from public.trades t where t.id = trade_id and t.user_id = trade_attachments.user_id)
) with check (
  exists (select 1 from public.profiles p where p.id = user_id and p.auth_user_id = (select auth.uid()))
  and exists (select 1 from public.trades t where t.id = trade_id and t.user_id = trade_attachments.user_id)
);
create policy attachments_owner_delete on public.trade_attachments
for delete to authenticated using (
  exists (select 1 from public.profiles p where p.id = user_id and p.auth_user_id = (select auth.uid()))
  and exists (select 1 from public.trades t where t.id = trade_id and t.user_id = trade_attachments.user_id)
);


-- Maintain updated_at consistently on profile and trade edits.
create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

create trigger profiles_set_updated_at
before update on public.profiles
for each row execute function public.set_updated_at();

create trigger trades_set_updated_at
before update on public.trades
for each row execute function public.set_updated_at();
