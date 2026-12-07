"""Pure formatting helpers for the read-only dashboard."""

from __future__ import annotations

import re
from datetime import datetime
from zoneinfo import ZoneInfo


BEIJING = ZoneInfo("Asia/Shanghai")
TIME_HINT = re.compile(
    r"(?:今天|今日|明天|明日|昨天|\d+\s*天前|\d{1,2}月\d{1,2}日|\d{4}[-/]\d{1,2}[-/]\d{1,2})"
)


def display_game_name(name_raw: str | None, title_raw: str | None) -> str:
    """Prefer the parser's name; fall back without platform title suffixes."""
    candidate = (name_raw or title_raw or "暂无名称").strip()
    candidate = re.sub(r"\s*-\s*(?:安卓官方下载\s*-\s*)?TapTap$", "", candidate)
    candidate = re.sub(r"\s*-\s*7723\s*游戏盒$", "", candidate)
    return candidate.strip() or "暂无名称"


def format_beijing(value: datetime | None) -> str:
    if value is None:
        return "暂无"
    if value.tzinfo is None:
        value = value.replace(tzinfo=ZoneInfo("UTC"))
    return value.astimezone(BEIJING).strftime("%Y-%m-%d %H:%M:%S")


def stage_and_time(
    description: str | None,
    download_action: str | None,
    is_test: object,
    detail_launch_date: str | None,
    detail_updated_at: str | None,
) -> tuple[str, str]:
    """Classify a card and use only the matching date visible on its detail page."""
    detail = (description or "").strip()
    action = (download_action or "").strip()
    test_flag = str(is_test).lower() in {"true", "1"}
    if test_flag or "测试" in detail or "公测" in detail or action == "试玩":
        stage = "测试"
    elif "版本更新" in detail:
        stage = "版本更新"
    else:
        stage = "发布"
    if stage == "版本更新":
        return stage, (detail_updated_at or "").strip() or "—"
    return stage, (detail_launch_date or "").strip() or "—"
