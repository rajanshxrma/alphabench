import numpy as np
import pandas as pd

from scripts.permutation_test import permutation_test

RNG = np.random.default_rng(1)
SCORES = pd.DataFrame(RNG.normal(size=(60, 20)))


def test_a_signal_that_predicts_returns_is_not_luck():
    returns = SCORES + RNG.normal(scale=2, size=SCORES.shape)
    result = permutation_test(SCORES, returns, shuffles=500)
    assert result["mean_ic"] > 0.2 and result["p_value_two_sided"] < 0.01


def test_mean_ic_matches_spearman_date_by_date():
    returns = pd.DataFrame(RNG.normal(size=SCORES.shape))
    expected = SCORES.corrwith(returns, axis=1, method="spearman").mean()
    assert np.isclose(permutation_test(SCORES, returns, shuffles=1)["mean_ic"], expected)


def test_persistent_scores_widen_the_null():
    # the same score every month is one bet, not sixty
    returns = pd.DataFrame(RNG.normal(size=SCORES.shape) + RNG.normal(scale=0.5, size=20))
    held = pd.DataFrame(np.tile(SCORES.iloc[0], (60, 1)))
    fresh = permutation_test(SCORES, returns, shuffles=500)["null_std"]
    assert permutation_test(held, returns, shuffles=500)["null_std"] > 2 * fresh
