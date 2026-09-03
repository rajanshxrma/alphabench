"""Sanity/property test: a signal with no real information should have IC
statistically indistinguishable from zero.

This is the "if your real signals don't beat this, that's itself worth
reporting honestly" check called for in the project spec. We compute the mean
IC of a random score across many independent seeds on the same fixture panel
used by the integration tests, and assert the across-seed average sits close
to zero -- the property a genuinely uninformative signal must have.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alphabench.backtest import run_backtest
from alphabench.ingest import load_panel_parquet
from alphabench.signals import add_random_signal, compute_signal_panel

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "panel_fixture.parquet"
N_SEEDS = 40


@pytest.fixture(scope="module")
def signal_panel():
    panel = load_panel_parquet(FIXTURE)
    return compute_signal_panel(panel)


def test_random_signal_mean_ic_is_near_zero_across_seeds(signal_panel):
    mean_ics = []
    for seed in range(N_SEEDS):
        sp = add_random_signal(signal_panel, seed=seed, col="rand")
        summary = run_backtest(sp, "rand")["summary"]
        mean_ics.append(summary["mean_ic"])

    mean_ics = np.array(mean_ics)
    grand_mean = mean_ics.mean()

    # Across 40 independent random signals, the average IC should be small --
    # nowhere near the +/-0.2 to +/-0.4 an actually-informative signal or a
    # single unlucky draw could show. This is a statistical bound, not an
    # exact-zero check: it would fail if the IC computation had a systematic
    # bias (e.g. accidentally leaking the forward return into the score).
    assert abs(grand_mean) < 0.05, (
        f"random signal's across-seed mean IC ({grand_mean:.4f}) is not close to "
        "zero -- suggests a bug (e.g. look-ahead leak) rather than noise"
    )


def test_random_signal_ic_is_not_systematically_positive_or_negative(signal_panel):
    """A second, independent check: the sign of the mean IC across seeds
    should itself be roughly balanced (no persistent directional bias)."""
    mean_ics = [
        run_backtest(add_random_signal(signal_panel, seed=seed, col="rand"), "rand")["summary"]["mean_ic"]
        for seed in range(N_SEEDS)
    ]
    positive = sum(1 for x in mean_ics if x > 0)
    negative = sum(1 for x in mean_ics if x < 0)
    # Neither sign should dominate overwhelmingly (would indicate a bug).
    assert positive >= N_SEEDS * 0.25
    assert negative >= N_SEEDS * 0.25
