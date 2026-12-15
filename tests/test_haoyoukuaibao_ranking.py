from pathlib import Path
import unittest

from mobile_hotspot.parsers import discover_haoyoukuaibao_hot_cards


class HaoYouKuaiBaoRankingTests(unittest.TestCase):
    def test_extracts_visible_public_card_fields(self):
        html = Path("tests/fixtures/haoyoukuaibao_hot_cards.html").read_text(encoding="utf-8")
        first, second = discover_haoyoukuaibao_hot_cards(html, "https://www.3839.com/top/hot.html", 10)
        self.assertEqual(first["source_game_id"], "149245")
        self.assertEqual(first["name_raw"], "异人之下-预下载")
        self.assertEqual(first["rank_position_raw"], "1")
        self.assertEqual(first["download_or_heat_raw"], "66.1万下载")
        self.assertEqual(first["game_size_raw"], "1.75G")
        self.assertEqual(first["game_types_raw"], ["多平台", "动漫改编", "3D"])
        self.assertEqual(second["platform_raw"], "移动")
        self.assertTrue(second["is_test"])


if __name__ == "__main__":
    unittest.main()
