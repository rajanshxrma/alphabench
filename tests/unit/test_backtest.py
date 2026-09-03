import numpy as np
import pandas as pd
import pytest

from alphabench.backtest import quantile_weights, turnover_between


def test_quantile_weights_long_short_split():
    # 10 names, scores 0..9 -> quintiles of 2, top 2 long, bottom 2 short.
    scores = pd.Series(range(10), index=[f"t{i}" for i in range(10)], dtype=float)
    w = quantile_weights(scores, n_quantiles=5)

    assert w.sum() == pytest.approx(0.0)  # dollar-neutral
    assert w[w > 0].sum() == pytest.approx(1.0)  # long leg = +100% NAV
    assert w[w < 0].sum() == pytest.approx(-1.0)  # short leg = -100% NAV
    assert (w[["t8", "t9"]] > 0).all()  # highest scores go long
    assert (w[["t0", "t1"]] < 0).all()  # lowest scores go short
    assert w["t4"] == 0.0 and w["t5"] == 0.0  # middle names excluded


def test_quantile_weights_nan_scores_excluded():
    scores = pd.Series([1, 2, 3, 4, 5, 6, 7, 8, 9, np.nan],
                        index=[f"t{i}" for i in range(10)], dtype=float)
    w = quantile_weights(scores, n_quantiles=5)
    assert w["t9"] == 0.0  # NaN name never gets a position
    assert w.sum() == pytest.approx(0.0)


def test_quantile_weights_too_few_names_returns_zero():
    scores = pd.Series([1.0, 2.0, 3.0], index=["a", "b", "c"])
    w = quantile_weights(scores, n_quantiles=5)
    assert (w == 0.0).all()


def test_turnover_between_full_flip():
    prev = pd.Series({"a": 1.0, "b": -1.0})
    curr = pd.Series({"a": -1.0, "b": 1.0})
    # Full long/short reversal: |(-1-1)| + |(1-(-1))| = 4, times 0.5 = 2.0
    assert turnover_between(prev, curr) == pytest.approx(2.0)


def test_turnover_between_no_change_is_zero():
    w = pd.Series({"a": 0.5, "b": -0.5})
    assert turnover_between(w, w) == pytest.approx(0.0)


def test_turnover_between_handles_new_and_dropped_names():
    prev = pd.Series({"a": 1.0})
    curr = pd.Series({"b": 1.0})
    # a goes from 1->0 (0.5 turnover) and b goes from 0->1 (0.5 turnover)
    assert turnover_between(prev, curr) == pytest.approx(1.0)
