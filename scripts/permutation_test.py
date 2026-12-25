#!/usr/bin/env python3
"""Could a signal's mean IC be luck? Reassign its scores to the wrong tickers and see.

Each shuffle gives every ticker another ticker's whole score history, the same swap on every
date. That keeps what makes a mean IC noisy (scores that persist from month to month, stocks
that move together) and breaks only the link between a score and its own stock's return. An
independent random score per month, as in random_baseline, would make the noise look smaller
than it is. Writes results/permutation_test.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from alphabench.ingest import load_panel_parquet  # noqa: E402
from alphabench.signals import compute_signal_panel  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SHUFFLES = 10_000


def standardized_ranks(wide):
    ranks = wide.rank(axis=1).to_numpy()
    ranks = ranks - ranks.mean(axis=1, keepdims=True)
    norm = np.sqrt((ranks**2).sum(axis=1, keepdims=True))
    return np.divide(ranks, norm, out=np.zeros_like(ranks), where=norm > 0)


def permutation_test(scores, returns, shuffles: int = SHUFFLES, seed: int = 0) -> dict:
    """scores and returns: wide frames, one row per date, one column per ticker, no gaps"""
    s, r = standardized_ranks(scores), standardized_ranks(returns)
    # entry (i, j): mean IC contribution of giving ticker j the score history of ticker i
    pair = s.T @ r / len(s)
    tickers = np.arange(pair.shape[0])
    observed = pair[tickers, tickers].sum()
    rng = np.random.default_rng(seed)
    null = np.array([pair[rng.permutation(tickers), tickers].sum() for _ in range(shuffles)])
    extreme = int((np.abs(null) >= abs(observed)).sum())
    return {
        "mean_ic": float(observed),
        "null_std": float(null.std(ddof=1)),
        "null_95pct_range": [float(q) for q in np.quantile(null, [0.025, 0.975])],
        "p_value_two_sided": (extreme + 1) / (shuffles + 1),
    }


def main() -> None:
    panel = compute_signal_panel(load_panel_parquet(ROOT / "data" / "raw" / "panel.parquet"))
    returns = panel.pivot(index="date", columns="ticker", values="fwd_return")
    out = {"shuffles": SHUFFLES, "n_tickers": returns.shape[1], "signals": {}}
    for signal in ["momentum_12_1", "mean_reversion_5d", "value_div_yield"]:
        scores = panel.pivot(index="date", columns="ticker", values=signal).dropna()
        result = permutation_test(scores, returns.loc[scores.index])
        out["signals"][signal] = {"n_dates": len(scores), **result}
    (ROOT / "results" / "permutation_test.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
