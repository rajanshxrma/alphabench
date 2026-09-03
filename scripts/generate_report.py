#!/usr/bin/env python3
"""Run the full backtest suite against cached data and write results/report.json
(plus one per-signal per-period CSV under results/periods/ for anyone who wants
to check the aggregate numbers by hand)."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from alphabench.backtest import run_backtest, N_QUANTILES  # noqa: E402
from alphabench.costs import DEFAULT_COST_BPS  # noqa: E402
from alphabench.ingest import load_panel_parquet  # noqa: E402
from alphabench.signals import (  # noqa: E402
    MIN_HISTORY, MOM_LOOKBACK, MOM_SKIP, REV_LOOKBACK, VALUE_WINDOW_DAYS,
    add_random_signal, compute_signal_panel,
)
from alphabench.universe import EXCHANGE_OF, TICKERS  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PANEL_PATH = ROOT / "data" / "raw" / "panel.parquet"
REPORT_PATH = ROOT / "results" / "report.json"
PERIODS_DIR = ROOT / "results" / "periods"

SIGNAL_DEFS = {
    "momentum_12_1": f"close[t-{MOM_SKIP}]/close[t-{MOM_LOOKBACK}] - 1 (12-1 month momentum, skip-month)",
    "mean_reversion_5d": f"-(close[t]/close[t-{REV_LOOKBACK}] - 1) (short-horizon reversal)",
    "value_div_yield": f"trailing {VALUE_WINDOW_DAYS}-day dividends / price[t] (point-in-time TTM dividend yield)",
    "random_baseline": "i.i.d. Uniform(-1, 1) per (date, ticker), seed=42 -- sanity check only",
}


def main() -> None:
    panel = load_panel_parquet(PANEL_PATH)
    sp = compute_signal_panel(panel)
    sp_r = add_random_signal(sp, seed=42, col="random_baseline")

    PERIODS_DIR.mkdir(parents=True, exist_ok=True)

    results = {}
    for col in ["momentum_12_1", "mean_reversion_5d", "value_div_yield", "random_baseline"]:
        res = run_backtest(sp_r, col, n_quantiles=N_QUANTILES, cost_bps=DEFAULT_COST_BPS)
        res["periods"].to_csv(PERIODS_DIR / f"{col}.csv")
        results[col] = {"definition": SIGNAL_DEFS[col], **res["summary"]}

    survives = [s for s in ["momentum_12_1", "mean_reversion_5d", "value_div_yield"]
                if results[s]["net_sharpe"] > 0 and results[s]["gross_sharpe"] > 0]
    fails = [s for s in ["momentum_12_1", "mean_reversion_5d", "value_div_yield"] if s not in survives]

    by_exchange = {}
    for t in TICKERS:
        by_exchange.setdefault(EXCHANGE_OF[t], []).append(t)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "universe": {
            "n_tickers": len(TICKERS),
            "tickers_by_exchange": by_exchange,
            "source": "Yahoo Finance (yfinance) daily OHLCV + dividends",
        },
        "data": {
            "start": str(panel["date"].min().date()),
            "end": str(panel["date"].max().date()),
            "n_raw_rows": int(len(panel)),
            "rebalance_frequency": "monthly",
            "n_rebalance_periods": int(sp["date"].nunique()),
            "min_history_days_required": MIN_HISTORY,
        },
        "portfolio_construction": {
            "method": "equal-weighted long/short quintile",
            "n_quantiles": N_QUANTILES,
            "long_leg": "top quintile by signal score, equal-weighted, sums to +100% NAV",
            "short_leg": "bottom quintile by signal score, equal-weighted, sums to -100% NAV",
            "gross_exposure": "200% (dollar-neutral)",
            "rationale": (
                "long/short chosen over long-only: 42 liquid large-cap names across "
                "three developed exchanges (US/UK/DE) is wide enough to support a clean "
                "8-name-per-leg quintile split with realistic shorting; a thinner "
                "universe would make long-only the honest choice instead."
            ),
        },
        "cost_model": {
            "type": "fixed bps per unit of one-way turnover",
            "bps": DEFAULT_COST_BPS,
            "turnover_definition": "0.5 * sum(|w_t - w_(t-1)|) across all names",
            "citation": "order-of-magnitude in line with Novy-Marx & Velikov (2016) large-cap cost assumptions; not a fitted/estimated number",
        },
        "signals": results,
        "findings": {
            "survives_net_of_costs": survives,
            "fails_net_of_costs": fails,
            "notes": (
                "mean_reversion_5d has a small positive gross Sharpe but ~150% average "
                "monthly turnover flips it net-negative after the 10bps cost model -- "
                "the signal decays too fast for monthly rebalancing to monetize cheaply. "
                "value_div_yield (TTM dividend yield) has a negative IC and negative "
                "Sharpe both gross and net over 2015-2026: high-yield names underperformed "
                "the universe median through this specific bull-market-heavy sample, so "
                "this proxy does not show the value premium reported in older/longer-sample "
                "academic literature. momentum_12_1 is the only signal here with positive "
                "Sharpe both gross and net of costs, though the margin over random-signal "
                "noise (see random_baseline) is modest -- see README Limitations."
            ),
        },
    }

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2, default=str) + "\n")
    print(f"wrote {REPORT_PATH}")
    for name, s in results.items():
        print(f"  {name}: IC={s['mean_ic']:.4f} gross_sharpe={s['gross_sharpe']:.3f} "
              f"net_sharpe={s['net_sharpe']:.3f} turnover={s['avg_turnover']:.3f}")


if __name__ == "__main__":
    main()
