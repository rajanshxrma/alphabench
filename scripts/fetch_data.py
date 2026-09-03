#!/usr/bin/env python3
"""Fetch (or refresh) the full universe from Yahoo Finance and cache to disk.

Usage: python scripts/fetch_data.py [--start 2015-01-01] [--end today] [--force]
"""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from alphabench.ingest import fetch_universe, CACHE_DIR  # noqa: E402
from alphabench.universe import UNIVERSE  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2015-01-01")
    ap.add_argument("--end", default=str(date.today()))
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / "data" / "raw" / "panel.parquet"))
    args = ap.parse_args()

    panel = fetch_universe(UNIVERSE, args.start, args.end, force=args.force, cache_dir=CACHE_DIR)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    panel.to_parquet(out_path, index=False)
    print(f"wrote {len(panel)} rows, {panel['ticker'].nunique()} tickers, "
          f"{panel['date'].min().date()}..{panel['date'].max().date()} -> {out_path}")


if __name__ == "__main__":
    main()
