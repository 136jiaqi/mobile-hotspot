import unittest

from mobile_hotspot.db.repository import persist_source_sample


class FakeCursor:
    def __init__(self):
        self.calls = []
        self.return_values = iter(({"id": "run-1"}, {"id": "source-game-1"}))

    def execute(self, query, params=None):
        self.calls.append((query, params))

    def fetchone(self):
        return next(self.return_values)


class FakeConnection:
    def __init__(self):
        self.cursor_instance = FakeCursor()

    def cursor(self):
        return self.cursor_instance


class RepositoryTests(unittest.TestCase):
    def test_persists_evidence_and_snapshot_without_creating_game(self):
        sample = {
            "source": "taptap_cn", "status": "completed", "listing_url": "https://example.test/top",
            "started_at_utc": "2026-12-03T00:00:00+00:00", "finished_at_utc": "2026-12-03T00:01:00+00:00",
            "items": [{
                "source_url": "https://example.test/app/1", "fetched_at_utc": "2026-12-03T00:00:30+00:00",
                "http_status": 200, "content_type": "text/html", "body_sha256": "a" * 64, "parser_version": "p2.0",
                "parsed_fields": {"source_game_id": "1", "title_raw": "真实游戏", "fields_raw": {
                    "list_name_raw": "热门榜", "rank_position_raw": "1", "download_or_heat_raw": "1 万"
                }},
            }],
        }
        connection = FakeConnection()
        actual = persist_source_sample(connection, sample)
        self.assertEqual(actual, {"ingest_runs": 1, "source_games": 1, "evidence": 1, "snapshots": 1})
        queries = "\n".join(query for query, _ in connection.cursor_instance.calls)
        self.assertIn("insert into public.ingest_run", queries)
        self.assertIn("insert into public.source_game", queries)
        self.assertIn("insert into public.source_evidence", queries)
        self.assertIn("insert into public.ranking_snapshot", queries)
        self.assertIn("download_action_raw", queries)
        self.assertNotIn("insert into public.game (", queries)

    def test_refuses_incomplete_sample(self):
        with self.assertRaisesRegex(ValueError, "only completed"):
            persist_source_sample(FakeConnection(), {"status": "blocked"})
