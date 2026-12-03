from pathlib import Path
import unittest

from mobile_hotspot.parsers import discover_hot_cards


class TapTapRankingParserTests(unittest.TestCase):
    def test_extracts_visible_hot_card_fields(self) -> None:
        html = (Path(__file__).parent / "fixtures" / "taptap_hot_card.html").read_text(encoding="utf-8")
        first, second = discover_hot_cards(html, "https://www.taptap.cn/top/index.php")
        self.assertEqual(first["source_game_id"], "776320")
        self.assertEqual(first["list_name_raw"], "热门榜")
        self.assertTrue(first["is_new"])
        self.assertEqual(first["rating_raw"], "8.2")
        self.assertEqual(first["platform_raw"], "移动/电脑")
        self.assertEqual(first["description_raw"], "明天 首发")
        self.assertEqual(first["download_action_raw"], "预下载")
        self.assertFalse(first["is_test"])
        self.assertEqual(second["platform_raw"], "移动")
        self.assertTrue(second["is_test"])
        self.assertEqual(second["download_action_raw"], "试玩")
