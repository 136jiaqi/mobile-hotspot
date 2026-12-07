from datetime import datetime, timezone
import unittest

from mobile_hotspot.presentation import display_game_name, format_beijing, stage_and_time


class PresentationTests(unittest.TestCase):
    def test_prefers_parsed_game_name(self) -> None:
        self.assertEqual(display_game_name("星布谷地", "星布谷地 - 安卓官方下载 - TapTap"), "星布谷地")

    def test_removes_taptap_suffix_when_no_parsed_name(self) -> None:
        self.assertEqual(display_game_name(None, "星布谷地 - 安卓官方下载 - TapTap"), "星布谷地")

    def test_converts_utc_to_beijing(self) -> None:
        value = datetime(2026, 12, 3, 0, 40, 33, tzinfo=timezone.utc)
        self.assertEqual(format_beijing(value), "2026-12-03 08:40:33")

    def test_keeps_observed_release_time_text(self) -> None:
        self.assertEqual(stage_and_time("3天前首发", "下载", False), ("发布", "3天前首发"))

    def test_keeps_observed_test_time_text(self) -> None:
        self.assertEqual(stage_and_time("12月14日全球公测", "试玩", True), ("测试", "12月14日全球公测"))

    def test_keeps_observed_update_time_text(self) -> None:
        self.assertEqual(stage_and_time("5天前新版本更新", "下载", False), ("版本更新", "5天前新版本更新"))
