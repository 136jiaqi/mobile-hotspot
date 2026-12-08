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

import requests
from bs4 import BeautifulSoup
from mobile_hotspot.parsers import discover_global_top_cards, discover_hot_cards, parse_detail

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
        listing = get(session, config["listing_url"])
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
            record = page_record(source, detail)
            record["source_item_id"] = listing_item.get("source_game_id") or source_item_id(source, detail.url)
            parsed = parse_detail(source, detail.url, detail.text)
            fields = parsed["fields_raw"]
            fields.update({key: value for key, value in listing_item.items() if key not in {"source_url", "source_game_id", "name_raw"}})
            parsed["fields_raw"] = fields
            parsed["name_raw"] = listing_item.get("name_raw") or parsed.get("name_raw")
            parsed["source_game_id"] = record["source_item_id"]
            record["parsed_fields"] = parsed
            result["items"].append(record)
    except PermissionError as error:
        result["status"] = "blocked"
        result["block_reason"] = str(error)
    except requests.RequestException as error:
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
