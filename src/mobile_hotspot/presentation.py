"""Pure formatting helpers for the read-only dashboard."""

from __future__ import annotations

import re
import json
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


def format_global_date(value: object) -> str:
    """Normalize explicit TapTap International detail dates to YYYY/MM/DD.

    The international public page uses English month/day/year or ISO dates.
    Keep any unrecognized visible value unchanged rather than guessing its order.
    """
    if not isinstance(value, str) or not value.strip():
        return ""
    raw = value.strip()
    for pattern in ("%m/%d/%Y", "%Y-%m-%d", "%Y/%m/%d", "%B %d, %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(raw, pattern).strftime("%Y/%m/%d")
        except ValueError:
            continue
    return raw


def stage_and_time(
    description: str | None,
    download_action: str | None,
    is_test: object,
    detail_launch_date: str | None,
    detail_updated_at: str | None,
) -> tuple[str, str]:
    """Classify a card and use only the matching date visible on its detail page."""
    detail = description.strip() if isinstance(description, str) else ""
    action = download_action.strip() if isinstance(download_action, str) else ""
    launch_date = detail_launch_date.strip() if isinstance(detail_launch_date, str) else ""
    updated_at = detail_updated_at.strip() if isinstance(detail_updated_at, str) else ""
    test_flag = str(is_test).lower() in {"true", "1"}
    if test_flag or "测试" in detail or "公测" in detail or action == "试玩":
        stage = "测试"
    elif "版本更新" in detail:
        stage = "版本更新"
    else:
        stage = "发布"
    if stage == "版本更新":
        return stage, updated_at or "—"
    return stage, launch_date or "—"


def prioritized_game_types(value: object) -> list[str]:
    """Return detail-page tags, prioritizing single/multiplayer/offline modes."""
    if isinstance(value, str):
        try:
            raw = json.loads(value)
        except json.JSONDecodeError:
            raw = []
    else:
        raw = value
    if not isinstance(raw, list):
        return []
    tags: list[str] = []
    for item in raw:
        tag = item.strip() if isinstance(item, str) else ""
        if tag and tag not in tags:
            tags.append(tag)
    preferred = [tag for tag in tags if any(keyword in tag for keyword in ("单人", "多人", "单机"))]
    return preferred + [tag for tag in tags if tag not in preferred]
