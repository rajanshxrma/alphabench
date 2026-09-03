"""Data ingestion: fetch OHLCV + dividends per ticker, cache to disk as Parquet.

Ingestion pattern
------------------
This follows the same shape as EquiFlow's extractor
(github.com/rajanshxrma/equiflow): fetch each symbol's full history in a single
request rather than one request per day, write it to a per-symbol cache file on
disk, and have every downstream step read from that cache instead of re-hitting
the network. AlphaBench is self-contained: it does not import or depend on
EquiFlow's code at runtime, only reimplements the same caching shape.

Why yfinance instead of Stooq's CSV endpoint
---------------------------------------------
EquiFlow's own README documents that Stooq's historical CSV export
(``stooq.com/q/d/l/``) now sits behind a JavaScript proof-of-work challenge and
had to be worked around by scraping the HTML data page. We re-verified this
directly against the live endpoint while building AlphaBench (2026-09-02): a
plain HTTP GET to ``/q/d/l/`` now returns a page that requires computing a
SHA-256 proof-of-work in-browser and POSTing the result to ``/__verify`` before
the real CSV is served. That is solvable in pure Python (the challenge is just
a hash puzzle), but it is fragile, undocumented, and can change without notice.
For a project whose entire point is trustworthy, reproducible numbers, we chose
the documented, stable Yahoo Finance API (via ``yfinance``) instead -- which is
explicitly allowed by this project's own spec ("real Stooq/yfinance equities
data"). Multi-exchange coverage (US/UK/DE) is preserved via Yahoo's ticker
suffix convention (``.L``, ``.DE``), matching EquiFlow's exchange coverage.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

CACHE_DIR = Path(__file__).resolve().parent.parent / "data" / "cache"
RAW_COLUMNS = ["date", "ticker", "exchange", "open", "high", "low", "close", "volume", "dividend"]


def _cache_path(ticker: str, cache_dir: Path) -> Path:
    safe = ticker.replace(".", "_")
    return cache_dir / f"{safe}.parquet"


def fetch_ticker(ticker: str, exchange: str, start: str, end: str, *, force: bool = False,
                  cache_dir: Path = CACHE_DIR) -> pd.DataFrame:
    """Fetch (or load cached) OHLCV + dividend history for one ticker.

    Dividends are attached point-in-time (each dividend row keyed to its real
    ex-date), so downstream signal code can compute trailing yields without any
    look-ahead: at any date t we only ever sum dividends paid on or before t.
    """
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = _cache_path(ticker, cache_dir)

    if path.exists() and not force:
        df = pd.read_parquet(path)
        df["date"] = pd.to_datetime(df["date"])
        return df

    import yfinance as yf  # imported lazily so cached/CI paths never need network

    tk = yf.Ticker(ticker)
    hist = tk.history(start=start, end=end, auto_adjust=False)
    if hist.empty:
        raise ValueError(f"no data returned for {ticker}")

    df = hist.reset_index()[["Date", "Open", "High", "Low", "Close", "Volume", "Dividends"]]
    df.columns = ["date", "open", "high", "low", "close", "volume", "dividend"]
    df["date"] = pd.to_datetime(df["date"]).dt.tz_localize(None)
    df["ticker"] = ticker
    df["exchange"] = exchange
    df = df[RAW_COLUMNS].sort_values("date").reset_index(drop=True)

    df.to_parquet(path, index=False)
    logger.info("fetched %s: %d rows -> %s", ticker, len(df), path)
    return df


def fetch_universe(universe: list[tuple[str, str]], start: str, end: str, *,
                    force: bool = False, cache_dir: Path = CACHE_DIR) -> pd.DataFrame:
    """Fetch/load the full universe and return one long-format panel DataFrame."""
    frames = []
    for ticker, exchange in universe:
        try:
            frames.append(fetch_ticker(ticker, exchange, start, end, force=force, cache_dir=cache_dir))
        except Exception as exc:  # noqa: BLE001 - continue building panel with what's available
            logger.warning("skipping %s: %s", ticker, exc)
    if not frames:
        raise RuntimeError("no tickers fetched successfully")
    panel = pd.concat(frames, ignore_index=True)
    panel = panel.sort_values(["date", "ticker"]).reset_index(drop=True)
    return panel


def load_panel_parquet(path: Path) -> pd.DataFrame:
    df = pd.read_parquet(path)
    df["date"] = pd.to_datetime(df["date"])
    return df
