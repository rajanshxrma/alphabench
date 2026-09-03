"""Cross-sectional signal construction.

Three classic signals, each computed per ticker at monthly rebalance dates using
only information available up to that date (no look-ahead):

* ``momentum_12_1``   -- 12-month minus most-recent-1-month price momentum:
                         close[t-21] / close[t-252] - 1 (skips the last ~21
                         trading days, the standard Jegadeesh-Titman skip-month
                         construction to avoid short-term reversal contamination).
* ``mean_reversion_5d`` -- negative 5-trading-day return: -(close[t]/close[t-5] - 1).
                         Short-horizon reversal: names that just fell are scored
                         higher.
* ``value_div_yield`` -- trailing-twelve-month dividend yield: sum of dividends
                         actually paid in the trailing 365 calendar days, divided
                         by the price on the rebalance date. Built from real
                         historical ex-dividend dates (see ingest.py), so it is
                         point-in-time correct and introduces no look-ahead --
                         unlike using today's trailing-P/E snapshot applied to
                         past dates, which is why this project uses dividend
                         yield rather than an earnings-based multiple as its
                         value proxy (see README > Limitations).

All rebalancing in this project is monthly, applied uniformly across all three
signals for a consistent, comparable engine. This likely understates the true
edge of the 5-day mean-reversion signal, which in practice is usually
implemented at daily/weekly frequency -- documented explicitly as a limitation.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

MOM_LOOKBACK = 252
MOM_SKIP = 21
REV_LOOKBACK = 5
VALUE_WINDOW_DAYS = 365
MIN_HISTORY = MOM_LOOKBACK + MOM_SKIP  # need this much history before a name is eligible


def build_wide_close(panel: pd.DataFrame) -> pd.DataFrame:
    """Wide close-price matrix, forward-filled across each ticker's own local
    exchange holidays (the combined date index spans US/UK/DE trading
    calendars, so a UK bank holiday shows as a gap in VOD.L's column even
    though US names traded that day; forward-filling carries the last real
    traded price forward, which is the accurate statement of what the position
    was worth, not a fabricated value)."""
    wide = panel.pivot(index="date", columns="ticker", values="close").sort_index()
    return wide.ffill()


def build_wide_dividend(panel: pd.DataFrame) -> pd.DataFrame:
    return panel.pivot(index="date", columns="ticker", values="dividend").sort_index().fillna(0.0)


def monthly_rebalance_dates(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Last trading date of each calendar month present in the index."""
    s = pd.Series(index, index=index)
    return s.groupby([index.year, index.month]).max().values


def momentum_12_1(close: pd.DataFrame, date: pd.Timestamp, loc: int) -> pd.Series:
    if loc < MOM_LOOKBACK:
        return pd.Series(np.nan, index=close.columns)
    p_skip = close.iloc[loc - MOM_SKIP]
    p_look = close.iloc[loc - MOM_LOOKBACK]
    return p_skip / p_look - 1.0


def mean_reversion_5d(close: pd.DataFrame, date: pd.Timestamp, loc: int) -> pd.Series:
    if loc < REV_LOOKBACK:
        return pd.Series(np.nan, index=close.columns)
    p_now = close.iloc[loc]
    p_prev = close.iloc[loc - REV_LOOKBACK]
    return -(p_now / p_prev - 1.0)


def value_ttm_div_yield(close: pd.DataFrame, div: pd.DataFrame, date: pd.Timestamp) -> pd.Series:
    window_start = date - pd.Timedelta(days=VALUE_WINDOW_DAYS)
    trailing = div.loc[(div.index > window_start) & (div.index <= date)]
    ttm_div = trailing.sum()
    price = close.loc[date]
    with np.errstate(divide="ignore", invalid="ignore"):
        yld = ttm_div / price
    return yld


def compute_signal_panel(panel: pd.DataFrame) -> pd.DataFrame:
    """Compute all three signals + next-period forward return at each monthly
    rebalance date, for every ticker with enough trailing history.

    Returns long-format DataFrame:
        date, ticker, momentum_12_1, mean_reversion_5d, value_div_yield, fwd_return
    where ``fwd_return`` is the ticker's simple return from this rebal date to
    the *next* rebal date (what a position put on today would have earned).
    """
    close = build_wide_close(panel)
    div = build_wide_dividend(panel)
    idx = close.index

    rebal_dates = pd.DatetimeIndex(sorted(monthly_rebalance_dates(idx)))
    loc_of = {d: i for i, d in enumerate(idx)}

    rows = []
    for i, date in enumerate(rebal_dates):
        loc = loc_of[date]
        mom = momentum_12_1(close, date, loc)
        rev = mean_reversion_5d(close, date, loc)
        val = value_ttm_div_yield(close, div, date)

        if i + 1 < len(rebal_dates):
            next_date = rebal_dates[i + 1]
            fwd = close.loc[next_date] / close.loc[date] - 1.0
        else:
            fwd = pd.Series(np.nan, index=close.columns)

        frame = pd.DataFrame({
            "momentum_12_1": mom,
            "mean_reversion_5d": rev,
            "value_div_yield": val,
            "fwd_return": fwd,
        })
        frame["date"] = date
        frame["ticker"] = frame.index
        rows.append(frame.reset_index(drop=True))

    out = pd.concat(rows, ignore_index=True)
    out = out.dropna(subset=["fwd_return"])
    return out[["date", "ticker", "momentum_12_1", "mean_reversion_5d", "value_div_yield", "fwd_return"]]


def add_random_signal(signal_panel: pd.DataFrame, seed: int = 0, col: str = "random") -> pd.DataFrame:
    """Attach an i.i.d. uniform random score per (date, ticker), for the sanity
    check that a random signal should have IC ~ 0 (see tests/property)."""
    rng = np.random.default_rng(seed)
    out = signal_panel.copy()
    out[col] = rng.uniform(-1, 1, size=len(out))
    return out
