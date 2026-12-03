"""Persist an evidence JSON file using DATABASE_URL from the environment."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

from mobile_hotspot.db import persist_source_sample


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Write completed source evidence to PostgreSQL.")
    parser.add_argument("evidence_file", type=Path)
    parser.add_argument("--source", help="Persist only this source key.")
    args = parser.parse_args()
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise SystemExit("DATABASE_URL is required; set it in your environment, never on the command line.")
    samples = json.loads(args.evidence_file.read_text(encoding="utf-8"))
    selected = [sample for sample in samples if not args.source or sample["source"] == args.source]
    if not selected:
        raise SystemExit("No matching source sample found.")
    separator = "&" if "?" in database_url else "?"
    connection_url = database_url if "sslmode=" in database_url else f"{database_url}{separator}sslmode=require"
    with psycopg.connect(connection_url, row_factory=psycopg.rows.dict_row) as connection:
        totals = {"ingest_runs": 0, "source_games": 0, "evidence": 0, "snapshots": 0}
        for sample in selected:
            result = persist_source_sample(connection, sample)
            for key, value in result.items():
                totals[key] += value
        connection.commit()
    print(json.dumps(totals, ensure_ascii=False))


if __name__ == "__main__":
    main()
