"""好游快爆公开热门榜渲染卡片解析器。"""

from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag


def _text(node: Tag | None) -> str | None:
    if not node:
        return None
    value = re.sub(r"\s+", " ", node.get_text(" ", strip=True)).strip()
    return value or None


def _tags(card: Tag) -> list[str]:
    values: list[str] = []
    for node in card.select(".sp-tags span"):
        value = _text(node)
        if value and value not in values:
            values.append(value)
    return values


def _metric_and_size(card: Tag) -> tuple[str | None, str | None]:
    text = _text(card.select_one(".game-text")) or ""
    metric = re.search(r"(\d+(?:\.\d+)?\s*(?:万|亿)?\s*(?:下载|热度))", text)
    size = re.search(r"(\d+(?:\.\d+)?\s*(?:KB|MB|GB|K|M|G))", text, flags=re.I)
    return (metric.group(1).replace(" ", "") if metric else None, size.group(1) if size else None)


def parse_hot_card(card: Tag, base_url: str) -> dict[str, object]:
    """Extract visible fields from one public rendered 热门榜 card."""
    container = card.select_one(".item-con")
    relative_url = (container or card).get("data-url", "")
    source_url = urljoin(base_url, relative_url)
    match = re.search(r"/a/(\d+)\.htm", source_url)
    tags = _tags(card)
    action = _text(card.select_one(".game-btn"))
    description = _text(card.select_one(".game-text"))
    all_visible = " ".join(value for value in (action, description, *tags) if value)
    metric, game_size = _metric_and_size(card)
    return {
        "source_url": source_url,
        "source_game_id": match.group(1) if match else None,
        "name_raw": _text(card.select_one(".sp-name")),
        "list_name_raw": "热门榜",
        "rank_position_raw": _text(card.select_one(".item-num")),
        "rating_raw": _text(card.select_one(".sp-score")),
        "platform_raw": "多平台" if "多平台" in tags else "移动",
        "description_raw": description,
        "download_action_raw": action,
        "is_test": "测试" in all_visible or action == "试玩",
        "game_types_raw": tags,
        "download_or_heat_raw": metric,
        "game_size_raw": game_size,
        "price_raw": action if action and re.search(r"[￥¥$]\s*\d", action) else None,
    }


def discover_haoyoukuaibao_hot_cards(html: str, base_url: str, limit: int = 10) -> list[dict[str, object]]:
    soup = BeautifulSoup(html, "html.parser")
    parsed = [parse_hot_card(card, base_url) for card in soup.select(".list-game .game-item")]
    return [item for item in parsed if item["source_url"] and item["name_raw"]][:limit]
