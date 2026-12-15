"""Parse only explicit, page-visible fields from approved source detail pages."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup
from .haoyoukuaibao_details import parse_haoyoukuaibao_fields


def _compact(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _first(pattern: str, value: str) -> str | None:
    match = re.search(pattern, value, flags=re.IGNORECASE)
    return _compact(match.group(1)) if match else None


def _title(soup: BeautifulSoup) -> str | None:
    og_title = soup.find("meta", attrs={"property": "og:title"})
    if og_title and og_title.get("content"):
        return _compact(og_title["content"])
    return _compact(soup.title.get_text(" ", strip=True)) if soup.title else None


def _name_from_title(source: str, title: str | None) -> str | None:
    if not title:
        return None
    if source == "taptap_cn":
        return re.sub(r"\s*-\s*(安卓官方下载\s*-\s*)?TapTap$", "", title).strip() or None
    if source == "taptap_global":
        return re.sub(r"\s+for\s+Android/iOS\s*-\s*TapTap$", "", title, flags=re.IGNORECASE).strip() or None
    if source == "7723":
        return re.sub(r"\s*(?:最新版|[\-_].*)$", "", title).strip() or None
    if source == "haoyoukuaibao_cn":
        return re.sub(r"\s*(?:-好游快爆|_好游快爆).*$", "", title).strip() or None
    return title


def _source_id(source: str, url: str) -> str | None:
    path = urlparse(url).path
    if source in {"taptap_cn", "taptap_global"}:
        pattern = r"/app/(\d+)"
    elif source == "haoyoukuaibao_cn":
        pattern = r"/a/(\d+)\.htm"
    else:
        pattern = r"/apps/(\d+)"
    match = re.search(pattern, path)
    return match.group(1) if match else None


def _taptap_fields(soup: BeautifulSoup, text: str) -> dict[str, object]:
    fields: dict[str, object] = {}
    rank = re.search(r"([\u4e00-\u9fffA-Za-z]+榜)\s*#\s*(\d+)", text)
    if rank:
        fields["list_name_raw"] = rank.group(1)
        fields["rank_position_raw"] = rank.group(2)
    for key, label in (("rating_raw", "评分"), ("review_count_raw", "评价"), ("follower_count_raw", "关注"),
                       ("download_or_heat_raw", "下载"), ("download_or_heat_raw", "热度"),
                       ("updated_at_raw", "最近更新"), ("launch_date_raw", "上线日期"),
                       ("game_size_raw", "游戏大小")):
        if key not in fields:
            value = _first(label + r"\s*(\d{4}-\d{2}-\d{2}|[0-9][0-9.,]*\s*[万亿]?(?:\s*(?:MB|GB))?)", text)
            if value:
                fields[key] = value
    tags: list[str] = []
    for tag in soup.select(".app-aside-overview__tag:not(.app-aside-overview__tag--measure)"):
        value = _compact(tag.get_text(" ", strip=True))
        if value and value not in tags:
            tags.append(value)
    if tags:
        fields["game_types_raw"] = tags
    labels = {
        "下载": "download_or_heat_raw",
        "关注": "follower_count_raw",
        "预约": "reservation_count_raw",
        "最近更新": "updated_at_raw",
        "上线日期": "launch_date_raw",
        "游戏大小": "game_size_raw",
        "厂商": "publisher_raw",
        "发行商": "publisher_raw",
        "开发商": "developer_raw",
    }
    for item in soup.select(".app-basic-info__item, .app-aside-overview__info-row"):
        label_node = item.select_one(".app-basic-info__title, .app-aside-overview__info-label")
        value_node = item.select_one(".app-basic-info__value, .app-aside-overview__info-value")
        if not label_node or not value_node:
            continue
        label = _compact(label_node.get_text(" ", strip=True))
        value = _compact(value_node.get_text(" ", strip=True))
        key = labels.get(label)
        if key and value:
            fields[key] = value
    intro = soup.select_one(".app-intro__summary")
    if intro:
        value = _compact(intro.get_text(" ", strip=True))
        if value:
            fields["intro_raw"] = value
    price = _first(r"(?:价格|售价)\s*([¥￥$€]\s*[0-9][0-9.,]*)", text)
    if price:
        fields["price_raw"] = price
    return fields


def _7723_fields(text: str) -> dict[str, str]:
    # The current public page uses generic words such as “版本” for several
    # different concepts (including installer metadata). Until stable page
    # selectors are validated, retain only title/ID and the raw evidence.
    return {}


def _taptap_global_fields(soup: BeautifulSoup) -> dict[str, object]:
    tags: list[str] = []
    for tag in soup.select(".app-info__base-info-tags .app-tags__item"):
        value = _compact(tag.get_text(" ", strip=True))
        if value and value not in tags:
            tags.append(value)
    fields: dict[str, object] = {"game_types_raw": tags} if tags else {}
    rating_node = soup.select_one(".ratings__current")
    rating = _compact(rating_node.get_text(" ", strip=True)) if rating_node else ""
    if rating:
        fields["rating_raw"] = rating
    labels = {
        "provider": "publisher_raw",
        "followers": "follower_count_raw",
        "downloads": "download_or_heat_raw",
        "size": "game_size_raw",
        "release date": "launch_date_raw",
        "last updated on": "updated_at_raw",
    }
    for item in soup.select(".about-content__item"):
        label_node = item.select_one(".about-content__item-label")
        value_node = item.select_one(".about-content__item-text")
        if not label_node or not value_node:
            continue
        label = _compact(label_node.get_text(" ", strip=True)).lower()
        value = _compact(value_node.get_text(" ", strip=True))
        field = labels.get(label)
        if field and value:
            fields[field] = value
    intro = soup.select_one(".app-description")
    if intro:
        value = _compact(intro.get_text(" ", strip=True))
        if value:
            fields["intro_raw"] = value
    return fields


def parse_detail(source: str, url: str, html: str | bytes) -> dict[str, object]:
    """Return explicit fields plus raw title; never invent a missing value."""
    soup = BeautifulSoup(html, "html.parser")
    text = _compact(soup.get_text(" ", strip=True))
    title = _title(soup)
    if source == "taptap_cn":
        fields: dict[str, object] = _taptap_fields(soup, text)
    elif source == "taptap_global":
        fields = _taptap_global_fields(soup)
    elif source == "haoyoukuaibao_cn":
        fields = parse_haoyoukuaibao_fields(soup)
    else:
        fields = _7723_fields(text)
    return {
        "source_game_id": _source_id(source, url),
        "source_url": url,
        "title_raw": title,
        "name_raw": _name_from_title(source, title),
        "fields_raw": fields,
    }
