import numpy as np
import pandas as pd
import pytest

from alphabench.signals import (
    MOM_LOOKBACK, MOM_SKIP, REV_LOOKBACK, build_wide_close, build_wide_dividend,
    mean_reversion_5d, momentum_12_1, value_ttm_div_yield,
)


def _dates(n):
    return pd.bdate_range("2015-01-02", periods=n)


def test_momentum_12_1_known_values():
    n = MOM_LOOKBACK + 30
    idx = _dates(n)
    # Price doubles linearly from 100 to 100+n-1 so we can compute exact ratios.
    prices = pd.Series(np.arange(100, 100 + n, dtype=float), index=idx)
    close = pd.DataFrame({"X": prices})
    loc = n - 1
    date = idx[loc]

    result = momentum_12_1(close, date, loc)
    expected = prices.iloc[loc - MOM_SKIP] / prices.iloc[loc - MOM_LOOKBACK] - 1.0
    assert result["X"] == pytest.approx(expected)


def test_momentum_12_1_insufficient_history_is_nan():
    idx = _dates(10)
    close = pd.DataFrame({"X": np.arange(10, dtype=float)}, index=idx)
    result = momentum_12_1(close, idx[5], 5)
    assert result.isna().all()


def test_mean_reversion_5d_sign_flip():
    idx = _dates(10)
    # Price falls over the last 5 days -> reversal signal should be positive.
    prices = pd.Series([100, 100, 100, 100, 100, 90, 90, 90, 90, 80.0], index=idx)
    close = pd.DataFrame({"X": prices})
    loc = 9
    result = mean_reversion_5d(close, idx[loc], loc)
    manual = -(prices.iloc[loc] / prices.iloc[loc - REV_LOOKBACK] - 1.0)
    assert result["X"] == pytest.approx(manual)
    assert result["X"] > 0  # price fell -> reversal score is positive


def test_value_ttm_div_yield_uses_only_trailing_dividends():
    idx = _dates(400)
    close = pd.DataFrame({"X": 100.0}, index=idx)
    div = pd.DataFrame({"X": 0.0}, index=idx)
    # One dividend ~280 calendar days back (within the 365-day TTM window) ...
    div.loc[idx[100], "X"] = 1.0
    # ... and one dividend far outside the 365-calendar-day trailing window.
    div.loc[idx[5], "X"] = 5.0

    date = idx[300]
    result = value_ttm_div_yield(close, div, date)
    # Only the in-window dividend should count.
    assert result["X"] == pytest.approx(1.0 / 100.0)


def test_value_ttm_div_yield_no_look_ahead():
    """A dividend paid *after* the evaluation date must never be counted."""
    idx = _dates(30)
    close = pd.DataFrame({"X": 100.0}, index=idx)
    div = pd.DataFrame({"X": 0.0}, index=idx)
    div.loc[idx[20], "X"] = 2.0  # paid after date-of-interest

    date = idx[10]
    result = value_ttm_div_yield(close, div, date)
    assert result["X"] == pytest.approx(0.0)


def test_build_wide_close_forward_fills_gaps():
    # Y trades all three days; X (a different exchange) has no row on day 2,
    # simulating a local holiday. The pivot's date index is the union of both
    # tickers' trading days, so X should show a gap that gets forward-filled.
    panel = pd.DataFrame({
        "date": pd.to_datetime([
            "2020-01-01", "2020-01-02", "2020-01-03",  # Y
            "2020-01-01", "2020-01-03",  # X (missing 01-02)
        ]),
        "ticker": ["Y", "Y", "Y", "X", "X"],
        "close": [1.0, 2.0, 3.0, 10.0, 12.0],
    })
    wide = build_wide_close(panel)
    assert wide.loc["2020-01-01", "X"] == 10.0
    assert wide.loc["2020-01-02", "X"] == 10.0  # forward-filled from 01-01
    assert wide.loc["2020-01-03", "X"] == 12.0
    assert wide.loc["2020-01-02", "Y"] == 2.0  # Y unaffected, had a real trade


def test_build_wide_dividend_fills_zero():
    panel = pd.DataFrame({
        "date": pd.to_datetime(["2020-01-01", "2020-01-02"]),
        "ticker": ["X", "X"],
        "dividend": [0.0, 0.5],
    })
    wide = build_wide_dividend(panel)
    assert wide.loc["2020-01-01", "X"] == 0.0
    assert wide.loc["2020-01-02", "X"] == 0.5
