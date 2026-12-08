from pathlib import Path
import unittest

from mobile_hotspot.parsers import parse_detail


FIXTURES = Path(__file__).parent / "fixtures"


class DetailParserTests(unittest.TestCase):
    def test_taptap_preserves_explicit_detail_fields(self) -> None:
        html = (FIXTURES / "taptap_detail.html").read_text(encoding="utf-8")
        actual = parse_detail("taptap_cn", "https://www.taptap.cn/app/776320?os=android", html)
        self.assertEqual(actual["source_game_id"], "776320")
        self.assertEqual(actual["name_raw"], "星布谷地")
        self.assertEqual(actual["fields_raw"]["list_name_raw"], "热门榜")
        self.assertEqual(actual["fields_raw"]["rank_position_raw"], "1")
        self.assertEqual(actual["fields_raw"]["follower_count_raw"], "201 万")
        self.assertEqual(actual["fields_raw"]["reservation_count_raw"], "35 万")
        self.assertEqual(actual["fields_raw"]["game_size_raw"], "560 MB")
        self.assertEqual(actual["fields_raw"]["publisher_raw"], "miHoYo")
        self.assertEqual(actual["fields_raw"]["intro_raw"], "公开可见的游戏介绍。")
        self.assertEqual(actual["fields_raw"]["launch_date_raw"], "2026-12-04")
        self.assertEqual(actual["fields_raw"]["game_types_raw"], ["模拟经营", "多人联机", "3D"])

    def test_7723_preserves_only_present_fields(self) -> None:
        html = (FIXTURES / "7723_detail.html").read_text(encoding="utf-8")
        actual = parse_detail("7723", "https://www.7723.cn/apps/28890", html)
        self.assertEqual(actual["source_game_id"], "28890")
        self.assertEqual(actual["name_raw"], "现代战舰：海战")
        self.assertEqual(actual["fields_raw"], {})
        self.assertNotIn("download_count_raw", actual["fields_raw"])


if __name__ == "__main__":
    unittest.main()
