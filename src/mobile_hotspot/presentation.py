"""Pure formatting helpers for the read-only dashboard."""

from __future__ import annotations

import re
from datetime import datetime
from zoneinfo import ZoneInfo


BEIJING = ZoneInfo("Asia/Shanghai")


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
