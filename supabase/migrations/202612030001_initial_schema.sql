-- Mobile Hotspot Platform: initial, source-traceable data model.
-- Apply through Supabase SQL Editor or the Supabase CLI. This migration contains
-- no credentials and creates no public read policy.

create extension if not exists pgcrypto;

create type public.release_market as enum ('cn', 'global', 'other', 'unknown');
create type public.ingest_status as enum ('running', 'completed', 'failed', 'blocked');
create type public.evidence_kind as enum ('listing', 'detail', 'manual', 'api');
create type public.score_evidence_type as enum ('observed', 'manual', 'ai_inference');
create type public.selection_status as enum (
  'discovered', 'watching', 'pending_rating', 'rated', 'pending_demand_analysis',
  'demand_analysis_in_progress', 'demand_confirmation_required',
  'pending_technical_assessment', 'technical_assessment_in_progress',
  'technical_passed', 'technical_validation_required', 'technical_failed',
  'pending_development_queue', 'queued', 'deferred', 'excluded'
);

create table public.data_source (
  source_key text primary key,
  display_name text not null,
  access_status text not null check (access_status in ('candidate', 'approved', 'restricted', 'blocked')),
  public_entry_url text not null,
  notes text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table public.ingest_run (
  id uuid primary key default gen_random_uuid(),
  source_key text not null references public.data_source(source_key),
  started_at timestamptz not null default now(),
  finished_at timestamptz,
  status public.ingest_status not null default 'running',
  trigger_kind text not null check (trigger_kind in ('scheduled', 'manual', 'backfill')),
  parser_version text not null,
  requested_url text,
  item_count integer not null default 0 check (item_count >= 0),
  error_summary text,
  created_at timestamptz not null default now()
);

create table public.game (
  id uuid primary key default gen_random_uuid(),
  canonical_name text not null,
  canonical_name_en text,
  developer_name text,
  publisher_name text,
  primary_genre text,
  selection_status public.selection_status not null default 'discovered',
  merge_state text not null default 'unreviewed' check (merge_state in ('unreviewed', 'confirmed', 'needs_review')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table public.game_release (
  id uuid primary key default gen_random_uuid(),
  game_id uuid not null references public.game(id) on delete cascade,
  market public.release_market not null default 'unknown',
  channel text not null default 'unknown',
  android_package_name text,
  release_name text,
  release_version text,
  launch_date date,
  release_status text,
  is_free boolean,
  price_raw text,
  currency_code text,
  source_of_truth text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique nulls not distinct (android_package_name, channel)
);

create table public.source_game (
  id uuid primary key default gen_random_uuid(),
  source_key text not null references public.data_source(source_key),
  source_game_id text not null,
  game_release_id uuid references public.game_release(id) on delete set null,
  detail_url text not null,
  title_raw text,
  first_seen_at timestamptz not null default now(),
  last_seen_at timestamptz not null default now(),
  merge_confidence numeric(4,3) check (merge_confidence between 0 and 1),
  merge_reviewed_at timestamptz,
  unique (source_key, source_game_id)
);

create table public.source_evidence (
  id uuid primary key default gen_random_uuid(),
  ingest_run_id uuid references public.ingest_run(id) on delete set null,
  source_game_id uuid references public.source_game(id) on delete set null,
  evidence_kind public.evidence_kind not null,
  source_url text not null,
  fetched_at timestamptz not null,
  http_status integer check (http_status between 100 and 599),
  content_type text,
  body_sha256 char(64) not null,
  parser_version text not null,
  extracted_raw jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  unique (source_url, fetched_at, body_sha256)
);

create table public.ranking_snapshot (
  id uuid primary key default gen_random_uuid(),
  ingest_run_id uuid not null references public.ingest_run(id) on delete cascade,
  source_game_id uuid not null references public.source_game(id) on delete cascade,
  list_key text not null,
  list_name_raw text not null,
  rank_position integer check (rank_position > 0),
  score_raw text,
  metric_label_raw text,
  metric_value_raw text,
  observed_at timestamptz not null,
  source_url text not null,
  created_at timestamptz not null default now(),
  unique (ingest_run_id, source_game_id, list_key)
);

create table public.competitor_resource (
  id uuid primary key default gen_random_uuid(),
  source_key text not null references public.data_source(source_key),
  source_resource_id text not null,
  source_game_id uuid references public.source_game(id) on delete set null,
  resource_url text not null,
  title_raw text,
  feature_description_raw text,
  published_at timestamptz,
  updated_at_source timestamptz,
  metric_label_raw text,
  metric_value_raw text,
  first_seen_at timestamptz not null default now(),
  last_seen_at timestamptz not null default now(),
  unique (source_key, source_resource_id)
);

create table public.rating_assessment (
  id uuid primary key default gen_random_uuid(),
  game_release_id uuid not null references public.game_release(id) on delete cascade,
  assessment_version integer not null,
  market_heat_score numeric(5,2) check (market_heat_score between 0 and 100),
  modification_demand_score numeric(5,2) check (modification_demand_score between 0 and 100),
  commercial_value_score numeric(5,2) check (commercial_value_score between 0 and 100),
  promotion_value_score numeric(5,2) check (promotion_value_score between 0 and 100),
  acquisition_ease_score numeric(5,2) check (acquisition_ease_score between 0 and 100),
  market_heat_evidence_type public.score_evidence_type,
  modification_demand_evidence_type public.score_evidence_type,
  commercial_value_evidence_type public.score_evidence_type,
  promotion_value_evidence_type public.score_evidence_type,
  acquisition_ease_evidence_type public.score_evidence_type,
  coverage numeric(5,4) not null default 0 check (coverage between 0 and 1),
  provisional_score numeric(5,2) check (provisional_score between 0 and 100),
  grade text check (grade in ('S', 'A', 'B', 'C', 'provisional')),
  rationale jsonb not null default '{}'::jsonb,
  created_by text not null default 'system',
  created_at timestamptz not null default now(),
  unique (game_release_id, assessment_version)
);

create index ingest_run_source_started_idx on public.ingest_run (source_key, started_at desc);
create index source_game_release_idx on public.source_game (game_release_id) where game_release_id is not null;
create index source_evidence_game_fetched_idx on public.source_evidence (source_game_id, fetched_at desc);
create index ranking_snapshot_game_list_observed_idx on public.ranking_snapshot (source_game_id, list_key, observed_at desc);
create index competitor_resource_game_updated_idx on public.competitor_resource (source_game_id, updated_at_source desc);

alter table public.data_source enable row level security;
alter table public.ingest_run enable row level security;
alter table public.game enable row level security;
alter table public.game_release enable row level security;
alter table public.source_game enable row level security;
alter table public.source_evidence enable row level security;
alter table public.ranking_snapshot enable row level security;
alter table public.competitor_resource enable row level security;
alter table public.rating_assessment enable row level security;

-- No anon/authenticated policies are intentionally created. Server-side jobs use
-- a database connection or service role; any browser-facing read policy must be
-- introduced explicitly in a later, reviewed migration.

insert into public.data_source (source_key, display_name, access_status, public_entry_url, notes)
values
  ('taptap_cn', 'TapTap 国内', 'restricted', 'https://www.taptap.cn/top/index.php', 'Public-page sample validated; authorization remains to be confirmed.'),
  ('taptap_global', 'TapTap 国际', 'restricted', 'https://www.taptap.io/', 'JavaScript-dependent ranking view; no production collector enabled.'),
  ('gameguardian', 'GameGuardian', 'blocked', 'https://gameguardian.net/forum/files/', 'Client-dependent access response; no automated collector enabled.'),
  ('7723', '7723 游戏盒', 'restricted', 'https://www.7723.cn/top/mod', 'Public-page sample validated; authorization remains to be confirmed.')
on conflict (source_key) do nothing;
