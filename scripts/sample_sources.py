"""Create a small, traceable evidence sample from approved public listing pages.

The program is intentionally conservative: a maximum of 25 detail pages per
source, one request at a time, and a pause between requests. It does not log
in, solve challenges, access hidden endpoints, download files, or retry an
access-control response. A source is stopped immediately on 401/403/429.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
import argparse
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup
from mobile_hotspot.parsers import (
    discover_global_top_cards,
    discover_haoyoukuaibao_hot_cards,
    discover_hot_cards,
    parse_detail,
)

MAX_DETAILS = 25
REQUEST_DELAY_SECONDS = 2.0
OUT_DIR = Path("artifacts/source-evidence")
HEADERS = {
    "User-Agent": "XMODhubDataFeasibilityProbe/0.1 (contact: 13648060599@163.com)",
    "Accept": "text/html,application/xhtml+xml",
}

SOURCES = {
    "taptap_cn": {
        "listing_url": "https://www.taptap.cn/top/index.php",
        "detail_prefix": "/app/",
        "list_key": "hot",
    },
    "taptap_global": {
        "listing_url": "https://www.taptap.io/top",
        "detail_prefix": "/app/",
        "list_key": "top_charts",
    },
    "haoyoukuaibao_cn": {
        "listing_url": "https://www.3839.com/top/hot.html",
        "detail_prefix": "/a/",
        "list_key": "hot",
        "rendered_listing": "true",
    },
    "7723": {
        "listing_url": "https://www.7723.cn/top/mod",
        "detail_prefix": "/apps/",
    },
}


def now() -> str:
    return datetime.now(UTC).isoformat()


def get(session: requests.Session, url: str) -> requests.Response:
    response = session.get(url, timeout=20, allow_redirects=True)
    if response.status_code in {401, 403, 429}:
        raise PermissionError(f"access boundary: HTTP {response.status_code} at {url}")
    response.raise_for_status()
    return response


def rendered_public_page(url: str, *, launch_notice: bool = False) -> requests.Response:
    """Render a public listing; stop rather than bypassing any access boundary."""
    try:
        from playwright.sync_api import Error as PlaywrightError, TimeoutError as PlaywrightTimeoutError, sync_playwright
    except ImportError as error:
        raise RuntimeError("Playwright is required for this rendered public source.") from error
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page(user_agent=HEADERS["User-Agent"])
            if launch_notice:
                page.route("**/*", lambda route: route.abort() if route.request.resource_type in {"image", "media", "font"} else route.continue_())
            navigation = page.goto(url, wait_until="commit" if launch_notice else "domcontentloaded", timeout=15_000 if launch_notice else 30_000)
            status = navigation.status if navigation else None
            if status in {401, 403, 429}:
                raise PermissionError(f"access boundary: HTTP {status} at {url}")
            if launch_notice:
                try:
                    page.get_by_text(re.compile(r"上线时间\s*[:：]?\s*\d{4}[-/]")).first.wait_for(timeout=6_000)
                except PlaywrightTimeoutError:
                    pass
            else:
                page.wait_for_selector(".list-game .game-item", timeout=30_000)
            html, final_url = page.content(), page.url
            browser.close()
    except PlaywrightError as error:
        raise RuntimeError(f"Public page could not be rendered: {url}") from error
    if any(marker in html for marker in ("访问过于频繁", "安全验证", "请完成验证")):
        raise PermissionError(f"access boundary: rendered page requested verification at {url}")
    response = requests.Response()
    response.status_code = status
    response.url = final_url
    response._content = html.encode("utf-8")
    response.headers["content-type"] = "text/html; charset=utf-8"
    return response


def page_record(source: str, response: requests.Response) -> dict[str, object]:
    soup = BeautifulSoup(response.content, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else None
    description = soup.find("meta", attrs={"name": "description"})
    og_title = soup.find("meta", attrs={"property": "og:title"})
    raw_text = soup.get_text(" ", strip=True)
    return {
        "source": source,
        "source_url": response.url,
        "fetched_at_utc": now(),
        "http_status": response.status_code,
        "content_type": response.headers.get("content-type"),
        "body_sha256": hashlib.sha256(response.content).hexdigest(),
        "parser_version": "p2.0",
        "title_raw": title,
        "og_title_raw": og_title.get("content") if og_title else None,
        "description_raw": description.get("content") if description else None,
        "text_preview": raw_text[:500],
    }


def discover_urls(listing_response: requests.Response, prefix: str, limit: int) -> list[str]:
    soup = BeautifulSoup(listing_response.content, "html.parser")
    listing_host = urlparse(listing_response.url).netloc
    urls: list[str] = []
    seen: set[str] = set()
    for anchor in soup.find_all("a", href=True):
        candidate = urljoin(listing_response.url, anchor["href"])
        parsed = urlparse(candidate)
        if parsed.netloc != listing_host or not parsed.path.startswith(prefix):
            continue
        if candidate not in seen:
            seen.add(candidate)
            urls.append(candidate)
    return urls[:limit]


def listing_items(source: str, listing_response: requests.Response, config: dict[str, str], limit: int) -> list[dict[str, object]]:
    if source == "taptap_cn" and config.get("list_key") == "hot":
        return discover_hot_cards(listing_response.text, listing_response.url, limit)
    if source == "taptap_global" and config.get("list_key") == "top_charts":
        return discover_global_top_cards(listing_response.text, listing_response.url, limit)
    if source == "haoyoukuaibao_cn" and config.get("list_key") == "hot":
        return discover_haoyoukuaibao_hot_cards(listing_response.text, listing_response.url, limit)
    return [{"source_url": url} for url in discover_urls(listing_response, config["detail_prefix"], limit)]


def global_listing_items(
    session: requests.Session,
    first_listing: requests.Response,
    config: dict[str, str],
    limit: int,
) -> list[dict[str, object]]:
    """Collect consecutive public Top Charts pages until the requested limit."""
    items = listing_items("taptap_global", first_listing, config, limit)
    page = 2
    while len(items) < limit:
        time.sleep(REQUEST_DELAY_SECONDS)
        listing = get(session, f"{config['listing_url']}?page={page}")
        page_items = listing_items("taptap_global", listing, config, limit - len(items))
        if not page_items:
            break
        items.extend(page_items)
        page += 1
    return items[:limit]


def source_item_id(source: str, url: str) -> str | None:
    if source in {"taptap_cn", "taptap_global"}:
        match = re.search(r"/app/(\d+)", url)
    elif source == "haoyoukuaibao_cn":
        match = re.search(r"/a/(\d+)\.htm", url)
    else:
        match = re.search(r"/apps/(\d+)", url)
    return match.group(1) if match else None


def run_source(session: requests.Session, source: str, config: dict[str, str], limit: int) -> dict[str, object]:
    result: dict[str, object] = {
        "source": source,
        "listing_url": config["listing_url"],
        "started_at_utc": now(),
        "status": "completed",
        "items": [],
    }
    try:
        listing = rendered_public_page(config["listing_url"]) if config.get("rendered_listing") == "true" else get(session, config["listing_url"])
        result["listing_evidence"] = page_record(source, listing)
        listed = (
            global_listing_items(session, listing, config, limit)
            if source == "taptap_global"
            else listing_items(source, listing, config, limit)
        )
        result["discovered_detail_count"] = len(listed)
        for index, listing_item in enumerate(listed, start=1):
            if index > 1:
                time.sleep(REQUEST_DELAY_SECONDS)
            detail = get(session, str(listing_item["source_url"]))
            parsed = parse_detail(source, detail.url, detail.content)
            today = datetime.now(ZoneInfo("Asia/Shanghai")).date().isoformat()
            if source == "haoyoukuaibao_cn" and (
                (parsed["fields_raw"].get("launch_status_raw") == "scheduled"
                 and parsed["fields_raw"]["launch_date_raw"][:10] >= today)
                or "预下载" in str(listing_item.get("name_raw", ""))
            ):
                time.sleep(REQUEST_DELAY_SECONDS)
                try:
                    rendered = rendered_public_page(detail.url, launch_notice=True)
                except RuntimeError:
                    rendered = None
                if rendered is not None:
                    rendered_fields = parse_detail(source, rendered.url, rendered.content)["fields_raw"]
                    if rendered_fields.get("launch_date_raw"):
                        parsed["fields_raw"].update(rendered_fields)
                        detail = rendered
            record = page_record(source, detail)
            record["source_item_id"] = listing_item.get("source_game_id") or source_item_id(source, detail.url)
            fields = parsed["fields_raw"]
            if source == "haoyoukuaibao_cn" and fields.get("launch_status_raw") == "scheduled":
                if fields["launch_date_raw"][:10] < today:
                    for key in ("launch_date_raw", "launch_status_raw", "launch_evidence_raw"):
                        fields.pop(key, None)
            fields.update({key: value for key, value in listing_item.items() if key not in {"source_url", "source_game_id", "name_raw"}})
            if source == "haoyoukuaibao_cn" and fields.get("download_count_raw"):
                fields["download_or_heat_raw"] = fields["download_count_raw"] + "下载"
            parsed["fields_raw"] = fields
            parsed["name_raw"] = listing_item.get("name_raw") or parsed.get("name_raw")
            parsed["source_game_id"] = record["source_item_id"]
            record["parsed_fields"] = parsed
            result["items"].append(record)
    except PermissionError as error:
        result["status"] = "blocked"
        result["block_reason"] = str(error)
    except (requests.RequestException, RuntimeError) as error:
        result["status"] = "failed"
        result["error"] = f"{type(error).__name__}: {error}"
    result["finished_at_utc"] = now()
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a low-frequency public-page evidence sample.")
    parser.add_argument("--source", choices=sorted(SOURCES), help="Run only one source.")
    parser.add_argument("--limit", type=int, default=8, choices=range(1, MAX_DETAILS + 1), metavar="1..25",
                        help="Maximum details per source; defaults to a conservative 8.")
    args = parser.parse_args()
    selected = {args.source: SOURCES[args.source]} if args.source else SOURCES
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with requests.Session() as session:
        session.headers.update(HEADERS)
        results = [run_source(session, name, config, args.limit) for name, config in selected.items()]
    output = OUT_DIR / f"sample-{datetime.now(UTC):%Y%m%dT%H%M%SZ}.json"
    output.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    for result in results:
        print(f"{result['source']}: {result['status']} ({len(result['items'])} details)")
    print(f"Saved: {output}")


if __name__ == "__main__":
    main()
