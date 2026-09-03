"""Vectorized cross-sectional long/short backtest engine.

For each monthly rebalance date and each signal:

1. Rank all eligible tickers by the signal score.
2. Form an equal-weighted long/short portfolio: top quintile long (weight
   +1/n_top each), bottom quintile short (weight -1/n_bottom each), everything
   else zero. Long and short legs are each dollar-normalized to 100% of NAV, so
   gross exposure is 200% (dollar-neutral). AlphaBench uses long/short rather
   than long-only because the universe (42 liquid large caps across three
   developed exchanges) is wide and liquid enough to support a clean quintile
   split with 8 names per leg -- long-only would only be the honest choice on a
   thinner universe where shorting the bottom leg isn't realistic.
3. Turnover is one-way: half the sum of absolute weight changes since the prior
   period (i.e. the fraction of NAV actually bought or sold that period).
4. Cost is charged via ``costs.cost_per_period`` and subtracted from the gross
   period return to get the net period return.
5. The period's Information Coefficient (IC) is the Spearman rank correlation
   between the signal score and the forward return, computed across all
   eligible tickers that period (not just the two extreme legs) -- the
   standard IC definition.

Sharpe ratios are annualized assuming a 0% risk-free rate (a standard
simplification for long/short market-neutral-style strategies) using sqrt(12)
since rebalancing is monthly.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from .costs import DEFAULT_COST_BPS, cost_per_period

N_QUANTILES = 5


def quantile_weights(scores: pd.Series, n_quantiles: int = N_QUANTILES) -> pd.Series:
    """Equal-weighted long top quantile / short bottom quantile weights.

    Returns a Series indexed like ``scores`` (NaNs -> weight 0, excluded from
    both legs and from quantile computation).
    """
    s = scores.dropna()
    weights = pd.Series(0.0, index=scores.index)
    if len(s) < n_quantiles * 2:
        # Not enough names for a clean split this period; skip (weights stay 0).
        return weights

    ranks = s.rank(method="first")
    bins = pd.qcut(ranks, n_quantiles, labels=False)
    top = s.index[bins == n_quantiles - 1]
    bottom = s.index[bins == 0]

    if len(top) > 0:
        weights.loc[top] = 1.0 / len(top)
    if len(bottom) > 0:
        weights.loc[bottom] = -1.0 / len(bottom)
    return weights


def turnover_between(prev_w: pd.Series, curr_w: pd.Series) -> float:
    idx = prev_w.index.union(curr_w.index)
    p = prev_w.reindex(idx, fill_value=0.0)
    c = curr_w.reindex(idx, fill_value=0.0)
    return 0.5 * (c - p).abs().sum()


def run_backtest(signal_panel: pd.DataFrame, signal_col: str, *,
                  n_quantiles: int = N_QUANTILES, cost_bps: float = DEFAULT_COST_BPS) -> dict:
    """Run the full backtest for one signal column.

    ``signal_panel`` must have columns: date, ticker, <signal_col>, fwd_return
    (see signals.compute_signal_panel). Returns a dict with a per-period
    DataFrame and aggregate summary stats (gross and net).
    """
    dates = sorted(signal_panel["date"].unique())
    periods = []
    prev_w = pd.Series(dtype=float)

    for date in dates:
        day = signal_panel[signal_panel["date"] == date].set_index("ticker")
        scores = day[signal_col]
        fwd = day["fwd_return"]

        w = quantile_weights(scores, n_quantiles)
        gross_ret = float((w * fwd).sum())
        to = turnover_between(prev_w, w)
        cost = cost_per_period(to, cost_bps)
        net_ret = gross_ret - cost

        valid = day.dropna(subset=[signal_col, "fwd_return"])
        if len(valid) >= 5:
            ic, _ = spearmanr(valid[signal_col], valid["fwd_return"])
        else:
            ic = np.nan

        periods.append({
            "date": date, "gross_return": gross_ret, "net_return": net_ret,
            "turnover": to, "cost": cost, "ic": ic, "n_names": len(valid),
        })
        prev_w = w

    perf = pd.DataFrame(periods).set_index("date").sort_index()
    return {"signal": signal_col, "periods": perf, "summary": summarize(perf)}


def _annualized_sharpe(returns: pd.Series, periods_per_year: int = 12) -> float:
    r = returns.dropna()
    if len(r) < 2 or r.std(ddof=1) == 0:
        return float("nan")
    return float(r.mean() / r.std(ddof=1) * np.sqrt(periods_per_year))


def summarize(perf: pd.DataFrame) -> dict:
    return {
        "n_periods": int(len(perf)),
        "mean_ic": float(perf["ic"].mean()),
        "ic_std": float(perf["ic"].std(ddof=1)),
        "ic_ir": float(perf["ic"].mean() / perf["ic"].std(ddof=1)) if perf["ic"].std(ddof=1) else float("nan"),
        "avg_turnover": float(perf["turnover"].mean()),
        "gross_sharpe": _annualized_sharpe(perf["gross_return"]),
        "net_sharpe": _annualized_sharpe(perf["net_return"]),
        "gross_ann_return": float(perf["gross_return"].mean() * 12),
        "net_ann_return": float(perf["net_return"].mean() * 12),
        "gross_total_return": float((1 + perf["gross_return"]).prod() - 1),
        "net_total_return": float((1 + perf["net_return"]).prod() - 1),
    }
