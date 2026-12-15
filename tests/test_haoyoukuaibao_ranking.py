from pathlib import Path
import unittest

from mobile_hotspot.parsers import discover_haoyoukuaibao_hot_cards, parse_detail


class HaoYouKuaiBaoRankingTests(unittest.TestCase):
    def test_release_uses_event_time_and_main_game_downloads(self):
        html = """
        <div id="gameUdLog"><ul>
          <li><span>2026-12-15</span><p>已于12.15晚20点追加公测福利；已于12.14早9点正式上线</p></li>
          <li><span>2026-12-11</span><p>将于12月14日上午11点正式上线</p></li>
        </ul></div>
        <div class="GD-info"><p class="sp-info"><span>5.3</span>29万下载人数</p></div>
        <aside>相关游戏 137.6万下载</aside>
        """
        fields = parse_detail("haoyoukuaibao_cn", "https://www.3839.com/a/182782.htm", html.encode())["fields_raw"]
        self.assertEqual(fields["launch_date_raw"], "2026-12-14 09:00")
        self.assertEqual(fields["launch_status_raw"], "released")
        self.assertEqual(fields["download_count_raw"], "29万")

    def test_preview_overrides_stale_schedule_and_preserves_minutes(self):
        html = """
        <aside><h2>上线预告</h2><p>上线时间 2026/12/17 08:30</p></aside>
        <div id="gameUdLog"><ul>
          <li><span>2026-12-14</span><p>已定档将于12月17日早8点正式上线</p></li>
        </ul></div>
        """
        url = "https://www.3839.com/a/149245.htm"
        fields = parse_detail("haoyoukuaibao_cn", url, html)["fields_raw"]
        self.assertEqual(fields["launch_date_raw"], "2026-12-17 08:30")
        self.assertEqual(fields["launch_status_raw"], "scheduled")
        log_only = html.split("</aside>")[1]
        fallback = parse_detail("haoyoukuaibao_cn", url, log_only)["fields_raw"]
        self.assertEqual(fallback["launch_date_raw"], "2026-12-17 08:00")
        self.assertEqual(fallback["launch_status_raw"], "scheduled")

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
