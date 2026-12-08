"""TapTap International public Top Charts parser."""

from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag


def _text(node: Tag | None) -> str | None:
    if not node:
        return None
    value = re.sub(r"\s+", " ", node.get_text(" ", strip=True)).strip()
    return value or None


def _source_id(url: str) -> str | None:
    match = re.search(r"/app/(\d+)", url)
    return match.group(1) if match else None


def _platforms(card: Tag) -> str | None:
    """Map only the platform SVGs visibly rendered on the public chart card."""
    platforms: list[str] = []
    for icon in card.select(".app-platforms__icon"):
        path = icon.select_one("path")
        drawing = path.get("d", "") if path else ""
        if drawing.startswith("M2.834 3.875"):
            label = "Android"
        elif drawing.startswith("M10.433 8.897"):
            label = "iOS"
        else:
            # The remaining visible platform mark on the tested chart cards
            # is the Windows logo. Do not infer platforms from text.
            label = "Windows"
        if label not in platforms:
            platforms.append(label)
    return "/".join(platforms) or None


def parse_top_chart_card(card: Tag, base_url: str) -> dict[str, object]:
    """Extract only visible values from one Top Charts row."""
    url = urljoin(base_url, card.get("href", ""))
    tags = [_text(node) for node in card.select(".app-row-card__tags .app-tags__item")]
    return {
        "source_url": url,
        "source_game_id": _source_id(url),
        "name_raw": _text(card.select_one(".app-title__content")),
        "list_name_raw": "Top Charts",
        "rank_position_raw": _text(card.select_one(".app-row-card__index")),
        "is_new": False,
        "rating_raw": _text(card.select_one(".app-rating__number")),
        "region_raw": _text(card.select_one(".app-title__label")),
        "platform_raw": _platforms(card),
        "description_raw": None,
        "download_action_raw": None,
        "is_test": False,
        "game_types_raw": [tag for tag in tags if tag],
    }


def discover_global_top_cards(html: str, base_url: str, limit: int = 10) -> list[dict[str, object]]:
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select("a.app-row-card[href^='/app/']")
    return [parse_top_chart_card(card, base_url) for card in cards[:limit]]
