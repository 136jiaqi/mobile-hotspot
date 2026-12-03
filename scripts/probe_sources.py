"""Public-page feasibility probe for the four v1 data sources.

This is deliberately a probe, not a scraper. It verifies that a documented
public entry point can be reached and records a reproducible, non-sensitive
response fingerprint. Do not add login, CAPTCHA, proxy rotation or access
control bypasses to this program.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import requests

SOURCES = {
    "taptap_cn_ranking": "https://www.taptap.cn/top/index.php",
    "taptap_cn_detail_sample": "https://www.taptap.cn/app/2301",
    "taptap_global_home": "https://www.taptap.io/",
    "gameguardian_files": "https://gameguardian.net/forum/files/",
    "7723_home": "https://www.7723.cn/",
    "7723_modified_ranking": "https://www.7723.cn/top/mod",
}

HEADERS = {
    "User-Agent": "XMODhubDataFeasibilityProbe/0.1 (contact: 13648060599@163.com)",
    "Accept": "text/html,application/xhtml+xml",
}


def probe(name: str, url: str) -> dict[str, object]:
    observed_at = datetime.now(UTC).isoformat()
    try:
        response = requests.get(url, headers=HEADERS, timeout=20, allow_redirects=True)
        body = response.content
        return {
            "source": name,
            "requested_url": url,
            "final_url": response.url,
            "observed_at_utc": observed_at,
            "status_code": response.status_code,
            "content_type": response.headers.get("content-type"),
            "bytes": len(body),
            "body_sha256": hashlib.sha256(body).hexdigest(),
            "accessible_publicly": response.ok,
            "note": "Only public-page reachability was tested; this is not permission to scrape.",
        }
    except requests.RequestException as error:
        return {
            "source": name,
            "requested_url": url,
            "observed_at_utc": observed_at,
            "accessible_publicly": False,
            "error": f"{type(error).__name__}: {error}",
        }


def main() -> None:
    results = [probe(name, url) for name, url in SOURCES.items()]
    output_dir = Path("artifacts/source-probes")
    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / f"probe-{datetime.now(UTC):%Y%m%dT%H%M%SZ}.json"
    output.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    for result in results:
        print(f"{result['source']}: {result.get('status_code', 'ERROR')} -> {result.get('final_url', result['requested_url'])}")
    print(f"Saved: {output}")


if __name__ == "__main__":
    main()
