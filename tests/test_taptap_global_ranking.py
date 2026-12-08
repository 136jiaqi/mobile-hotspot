from pathlib import Path
import unittest

from mobile_hotspot.parsers import discover_global_top_cards, parse_detail


FIXTURES = Path(__file__).parent / "fixtures"


class TapTapGlobalRankingParserTests(unittest.TestCase):
    def test_extracts_visible_top_chart_fields(self) -> None:
        html = (FIXTURES / "taptap_global_top.html").read_text(encoding="utf-8")
        [actual] = discover_global_top_cards(html, "https://www.taptap.io/top")
        self.assertEqual(actual["source_game_id"], "58")
        self.assertEqual(actual["list_name_raw"], "Top Charts")
        self.assertEqual(actual["rank_position_raw"], "1")
        self.assertEqual(actual["rating_raw"], "8.8")
        self.assertEqual(actual["region_raw"], "Global")
        self.assertEqual(actual["platform_raw"], "Android/iOS/Windows")
        self.assertEqual(actual["game_types_raw"], ["Racing", "Simulation", "Arcade"])

    def test_extracts_global_detail_title_rating_and_types(self) -> None:
        html = (FIXTURES / "taptap_global_detail.html").read_text(encoding="utf-8")
        actual = parse_detail("taptap_global", "https://www.taptap.io/app/58", html)
        self.assertEqual(actual["source_game_id"], "58")
        self.assertEqual(actual["name_raw"], "Need for Speed No Limits")
        self.assertEqual(actual["fields_raw"]["rating_raw"], "8.8")
        self.assertEqual(actual["fields_raw"]["game_types_raw"], ["Racing", "Simulation", "Multiplayer"])
        self.assertEqual(actual["fields_raw"]["follower_count_raw"], "1.7M")
        self.assertEqual(actual["fields_raw"]["download_or_heat_raw"], "1.6M")
        self.assertEqual(actual["fields_raw"]["launch_date_raw"], "06/14/2012")
        self.assertEqual(actual["fields_raw"]["updated_at_raw"], "01/07/2026")
        self.assertEqual(actual["fields_raw"]["publisher_raw"], "Electronic Arts")
        self.assertEqual(actual["fields_raw"]["game_size_raw"], "2.1 GB")
        self.assertEqual(actual["fields_raw"]["intro_raw"], "Public game introduction.")
