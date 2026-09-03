"""End-to-end pipeline test on the frozen fixture panel (no network access).

Exercises the real path: cached OHLCV+dividend panel -> signal computation ->
long/short backtest -> summary stats, and checks the outputs are internally
consistent (right shapes, bounded ratios, no exceptions) rather than re-pinning
exact numbers (those live in results/report.json, generated from the *full*
universe/date range, not this 10-ticker/4-year fixture).
"""
from pathlib import Path

import pandas as pd
import pytest

from alphabench.backtest import run_backtest
from alphabench.ingest import load_panel_parquet
from alphabench.signals import add_random_signal, compute_signal_panel

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "panel_fixture.parquet"

REAL_SIGNALS = ["momentum_12_1", "mean_reversion_5d", "value_div_yield"]


@pytest.fixture(scope="module")
def panel():
    assert FIXTURE.exists(), "committed fixture missing -- see tests/fixtures/panel_fixture.parquet"
    return load_panel_parquet(FIXTURE)


@pytest.fixture(scope="module")
def signal_panel(panel):
    sp = compute_signal_panel(panel)
    return add_random_signal(sp, seed=7, col="random_baseline")


def test_fixture_has_expected_shape(panel):
    assert panel["ticker"].nunique() == 10
    assert panel["date"].min() <= pd.Timestamp("2016-02-01")
    assert panel["date"].max() >= pd.Timestamp("2019-12-01")
    assert set(panel.columns) >= {"date", "ticker", "exchange", "open", "high", "low", "close", "volume", "dividend"}


def test_signal_panel_has_no_missing_forward_returns(signal_panel):
    assert signal_panel["fwd_return"].isna().sum() == 0
    assert len(signal_panel) > 0


def test_signal_panel_covers_multiple_rebalance_dates(signal_panel):
    # 4 years of data minus ~13 months burn-in for momentum's 252+21 day
    # lookback should still leave a couple dozen monthly rebalances.
    assert signal_panel["date"].nunique() >= 20


@pytest.mark.parametrize("col", REAL_SIGNALS + ["random_baseline"])
def test_backtest_runs_end_to_end_and_is_well_formed(signal_panel, col):
    result = run_backtest(signal_panel, col)
    perf, summary = result["periods"], result["summary"]

    assert len(perf) == signal_panel["date"].nunique()
    assert (perf["turnover"] >= 0).all() and (perf["turnover"] <= 2.0001).all()
    assert (perf["ic"].dropna().abs() <= 1.0001).all()
    assert (perf["cost"] >= 0).all()
    # Net return can never exceed gross return (cost is non-negative).
    assert (perf["net_return"] <= perf["gross_return"] + 1e-12).all()

    for key in ["mean_ic", "avg_turnover", "gross_sharpe", "net_sharpe"]:
        assert key in summary


def test_net_sharpe_never_exceeds_gross_sharpe(signal_panel):
    for col in REAL_SIGNALS + ["random_baseline"]:
        summary = run_backtest(signal_panel, col)["summary"]
        if summary["gross_sharpe"] == summary["gross_sharpe"]:  # not NaN
            assert summary["net_sharpe"] <= summary["gross_sharpe"] + 1e-9
