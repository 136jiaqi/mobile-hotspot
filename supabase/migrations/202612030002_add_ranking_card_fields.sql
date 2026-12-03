-- Visible fields from the TapTap China public ranking card.
alter table public.ranking_snapshot
  add column if not exists is_new boolean not null default false,
  add column if not exists platform_raw text,
  add column if not exists description_raw text,
  add column if not exists download_action_raw text,
  add column if not exists is_test boolean not null default false;
