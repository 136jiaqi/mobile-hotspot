"""Transaction-safe writes for source evidence and ranking snapshots."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol


class Cursor(Protocol):
    def execute(self, query: str, params: Mapping[str, Any] | None = None) -> Any: ...
    def fetchone(self) -> Mapping[str, Any]: ...


class Connection(Protocol):
    def cursor(self) -> Cursor: ...


def _as_positive_int(value: object) -> int | None:
    try:
        parsed = int(str(value))
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None


def _upsert_source_game(cursor: Cursor, source_key: str, item: Mapping[str, Any]) -> Any:
    parsed = item.get("parsed_fields") or {}
    source_game_id = parsed.get("source_game_id") or item.get("source_item_id")
    if not source_game_id:
        raise ValueError(f"missing source game ID for {item.get('source_url')}")
    cursor.execute(
        """
        insert into public.source_game (source_key, source_game_id, detail_url, title_raw)
        values (%(source_key)s, %(source_game_id)s, %(detail_url)s, %(title_raw)s)
        on conflict (source_key, source_game_id) do update
          set detail_url = excluded.detail_url,
              title_raw = coalesce(excluded.title_raw, public.source_game.title_raw),
              last_seen_at = now()
        returning id
        """,
        {
            "source_key": source_key,
            "source_game_id": str(source_game_id),
            "detail_url": item["source_url"],
            "title_raw": parsed.get("title_raw") or item.get("title_raw"),
        },
    )
    return cursor.fetchone()["id"]


def _insert_evidence(cursor: Cursor, run_id: Any, source_game_id: Any, item: Mapping[str, Any]) -> None:
    cursor.execute(
        """
        insert into public.source_evidence
          (ingest_run_id, source_game_id, evidence_kind, source_url, fetched_at,
           http_status, content_type, body_sha256, parser_version, extracted_raw)
        values
          (%(run_id)s, %(source_game_id)s, 'detail', %(source_url)s, %(fetched_at)s,
           %(http_status)s, %(content_type)s, %(body_sha256)s, %(parser_version)s,
           %(extracted_raw)s::jsonb)
        on conflict (source_url, fetched_at, body_sha256) do nothing
        """,
        {
            "run_id": run_id,
            "source_game_id": source_game_id,
            "source_url": item["source_url"],
            "fetched_at": item["fetched_at_utc"],
            "http_status": item.get("http_status"),
            "content_type": item.get("content_type"),
            "body_sha256": item["body_sha256"],
            "parser_version": item["parser_version"],
            "extracted_raw": _json(item.get("parsed_fields") or {}),
        },
    )


def _json(value: object) -> str:
    import json
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _insert_snapshot(cursor: Cursor, run_id: Any, source_game_id: Any, item: Mapping[str, Any]) -> bool:
    fields = (item.get("parsed_fields") or {}).get("fields_raw") or {}
    list_name = fields.get("list_name_raw")
    rank = _as_positive_int(fields.get("rank_position_raw"))
    if not list_name or not rank:
        return False
    metric_value = fields.get("download_or_heat_raw")
    cursor.execute(
        """
        insert into public.ranking_snapshot
          (ingest_run_id, source_game_id, list_key, list_name_raw, rank_position,
           score_raw, metric_label_raw, metric_value_raw, is_new, platform_raw,
           description_raw, download_action_raw, is_test, observed_at, source_url)
        values
          (%(run_id)s, %(source_game_id)s, %(list_key)s, %(list_name_raw)s, %(rank_position)s,
           %(score_raw)s, %(metric_label_raw)s, %(metric_value_raw)s, %(is_new)s, %(platform_raw)s,
           %(description_raw)s, %(download_action_raw)s, %(is_test)s, %(observed_at)s, %(source_url)s)
        on conflict (ingest_run_id, source_game_id, list_key) do nothing
        """,
        {
            "run_id": run_id,
            "source_game_id": source_game_id,
            "list_key": list_name,
            "list_name_raw": list_name,
            "rank_position": rank,
            "score_raw": fields.get("rating_raw"),
            "metric_label_raw": "下载或热度" if metric_value else None,
            "metric_value_raw": metric_value,
            "is_new": bool(fields.get("is_new")),
            "platform_raw": fields.get("platform_raw"),
            "description_raw": fields.get("description_raw"),
            "download_action_raw": fields.get("download_action_raw"),
            "is_test": bool(fields.get("is_test")),
            "observed_at": item["fetched_at_utc"],
            "source_url": item["source_url"],
        },
    )
    return True


def persist_source_sample(connection: Connection, sample: Mapping[str, Any], trigger_kind: str = "manual") -> dict[str, int]:
    """Persist one completed source sample inside the caller's transaction.

    The caller owns commit/rollback. This keeps scheduled jobs able to roll back
    an entire source run if any write fails.
    """
    if sample.get("status") != "completed":
        raise ValueError("only completed samples may be persisted")
    source_key = str(sample["source"])
    items = sample.get("items") or []
    cursor = connection.cursor()
    cursor.execute(
        """
        insert into public.ingest_run
          (source_key, started_at, finished_at, status, trigger_kind, parser_version, requested_url, item_count)
        values
          (%(source_key)s, %(started_at)s, %(finished_at)s, 'completed', %(trigger_kind)s,
           %(parser_version)s, %(requested_url)s, %(item_count)s)
        returning id
        """,
        {
            "source_key": source_key,
            "started_at": sample["started_at_utc"],
            "finished_at": sample["finished_at_utc"],
            "trigger_kind": trigger_kind,
            "parser_version": "p2.0",
            "requested_url": sample["listing_url"],
            "item_count": len(items),
        },
    )
    run_id = cursor.fetchone()["id"]
    snapshot_count = 0
    for item in items:
        source_game_id = _upsert_source_game(cursor, source_key, item)
        _insert_evidence(cursor, run_id, source_game_id, item)
        snapshot_count += int(_insert_snapshot(cursor, run_id, source_game_id, item))
    return {"ingest_runs": 1, "source_games": len(items), "evidence": len(items), "snapshots": snapshot_count}
