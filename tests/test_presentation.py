from datetime import datetime, timezone
import unittest

from mobile_hotspot.presentation import display_game_name, format_beijing, format_global_date, prioritized_game_types, stage_and_time


class PresentationTests(unittest.TestCase):
    def test_prefers_parsed_game_name(self) -> None:
        self.assertEqual(display_game_name("星布谷地", "星布谷地 - 安卓官方下载 - TapTap"), "星布谷地")

    def test_removes_taptap_suffix_when_no_parsed_name(self) -> None:
        self.assertEqual(display_game_name(None, "星布谷地 - 安卓官方下载 - TapTap"), "星布谷地")

    def test_converts_utc_to_beijing(self) -> None:
        value = datetime(2026, 12, 3, 0, 40, 33, tzinfo=timezone.utc)
        self.assertEqual(format_beijing(value), "2026-12-03 08:40:33")

    def test_normalizes_global_detail_date_to_year_month_day(self) -> None:
        self.assertEqual(format_global_date("06/14/2012"), "2012/06/14")
        self.assertEqual(format_global_date("2026-01-07"), "2026/01/07")
        self.assertEqual(format_global_date("June 14, 2012"), "2012/06/14")

    def test_uses_detail_page_release_date(self) -> None:
        self.assertEqual(
            stage_and_time("3天前首发", "下载", False, "2026-12-04", "2026-12-01"),
            ("发布", "2026-12-04"),
        )

    def test_uses_detail_page_test_start_date(self) -> None:
        self.assertEqual(
            stage_and_time("休闲 横屏", "试玩", True, "2026-12-14", None),
            ("测试", "2026-12-14"),
        )

    def test_uses_detail_page_update_date(self) -> None:
        self.assertEqual(
            stage_and_time("5天前新版本更新", "下载", False, "2025-07-01", "2026-12-01"),
            ("版本更新", "2026-12-01"),
        )

    def test_handles_missing_detail_dates(self) -> None:
        self.assertEqual(stage_and_time("休闲 横屏", "下载", False, None, float("nan")), ("发布", "—"))

    def test_prioritizes_play_mode_tags_before_other_types(self) -> None:
        actual = prioritized_game_types('["RPG", "3D", "多人联机", "单机", "冒险"]')
        self.assertEqual(actual, ["多人联机", "单机", "RPG", "3D", "冒险"])
