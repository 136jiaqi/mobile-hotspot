"""TapTap China public hot-ranking card parser."""

from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag


def _text(node: Tag | None) -> str | None:
    if not node:
        return None
    value = re.sub(r"\s+", " ", node.get_text(" ", strip=True)).strip()
    return value or None


def parse_hot_card(card: Tag, base_url: str) -> dict[str, object]:
    """Extract only fields visibly rendered on a single 热门榜 card."""
    title_label = _text(card.select_one(".ranking-card__title-label"))
    action = _text(card.select_one(".ranking-card__download-btn"))
    hint = _text(card.select_one(".ranking-card__hint"))
    labels = _text(card.select_one(".ranking-card__label-tags"))
    platform = _text(card.select_one(".ranking-card__platform-tag")) or "移动"
    description = hint or labels
    rank_text = _text(card.select_one(".ranking-card__rank-number"))
    return {
        "source_url": urljoin(base_url, card.get("href", "")),
        "source_game_id": (card.get("data-scroll-restore-anchor", "").split(":", 1) + [None])[1],
        "name_raw": _text(card.select_one(".ranking-card__title")),
        "list_name_raw": "热门榜",
        "rank_position_raw": rank_text,
        "is_new": card.select_one(".ranking-card__new-badge") is not None,
        "rating_raw": _text(card.select_one(".ranking-card__rating")),
        "platform_raw": platform,
        "description_raw": description,
        "download_action_raw": action,
        "title_label_raw": title_label,
        "is_test": bool((title_label and "测试" in title_label) or action == "试玩"),
    }


def discover_hot_cards(html: str, base_url: str, limit: int = 10) -> list[dict[str, object]]:
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select('a.ranking-card[data-scroll-restore-anchor^="hot:"]')
    return [parse_hot_card(card, base_url) for card in cards[:limit]]
