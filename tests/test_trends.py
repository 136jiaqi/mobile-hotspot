from datetime import datetime, timedelta, timezone
import unittest

from mobile_hotspot.analysis.trends import compare_ranks


class TrendTests(unittest.TestCase):
    def setUp(self) -> None:
        self.start = datetime(2026, 12, 3, tzinfo=timezone.utc)

    def test_refuses_same_day_snapshots(self) -> None:
        actual = compare_ranks(10, self.start, 3, self.start + timedelta(hours=2))
        self.assertFalse(actual.eligible)
        self.assertEqual(actual.trend, "insufficient_history")
        self.assertIsNone(actual.rank_change)

    def test_lower_current_rank_is_rising(self) -> None:
        actual = compare_ranks(10, self.start, 3, self.start + timedelta(hours=24))
        self.assertTrue(actual.eligible)
        self.assertEqual(actual.trend, "rising")
        self.assertEqual(actual.rank_change, 7)

    def test_higher_current_rank_is_falling(self) -> None:
        actual = compare_ranks(3, self.start, 10, self.start + timedelta(days=7))
        self.assertTrue(actual.eligible)
        self.assertEqual(actual.trend, "falling")
        self.assertEqual(actual.rank_change, -7)
