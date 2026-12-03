"""Report only rankings with a prior comparable snapshot at least 12 hours old."""

from __future__ import annotations

import json
import os

import psycopg
from dotenv import load_dotenv


QUERY = """
with latest as (
  select distinct on (rs.source_game_id, rs.list_key)
    rs.source_game_id, rs.list_key, rs.list_name_raw, rs.rank_position, rs.observed_at
  from public.ranking_snapshot rs
  order by rs.source_game_id, rs.list_key, rs.observed_at desc, rs.created_at desc
)
select
  ds.source_key,
  sg.source_game_id,
  sg.title_raw,
  latest.list_key,
  latest.list_name_raw,
  previous.rank_position as previous_rank,
  previous.observed_at as previous_observed_at,
  latest.rank_position as current_rank,
  latest.observed_at as current_observed_at,
  extract(epoch from (latest.observed_at - previous.observed_at)) / 3600 as elapsed_hours,
  previous.rank_position - latest.rank_position as rank_change
from latest
join lateral (
  select rs.rank_position, rs.observed_at
  from public.ranking_snapshot rs
  where rs.source_game_id = latest.source_game_id
    and rs.list_key = latest.list_key
    and rs.observed_at <= latest.observed_at - interval '12 hours'
  order by rs.observed_at desc, rs.created_at desc
  limit 1
) previous on true
join public.source_game sg on sg.id = latest.source_game_id
join public.data_source ds on ds.source_key = sg.source_key
order by rank_change desc, latest.observed_at desc
"""


def main() -> None:
    load_dotenv()
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise SystemExit("DATABASE_URL is required; it must not be passed on the command line.")
    separator = "&" if "?" in database_url else "?"
    connection_url = database_url if "sslmode=" in database_url else f"{database_url}{separator}sslmode=require"
    with psycopg.connect(connection_url, row_factory=psycopg.rows.dict_row) as connection:
        with connection.cursor() as cursor:
            cursor.execute(QUERY)
            rows = cursor.fetchall()
    print(json.dumps({"minimum_interval_hours": 12, "comparable_rankings": rows}, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
