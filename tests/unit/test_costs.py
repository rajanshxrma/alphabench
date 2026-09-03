import pytest

from alphabench.costs import cost_per_period, net_return


def test_cost_per_period_basic():
    # 100% turnover at 10bps costs exactly 10bps of NAV.
    assert cost_per_period(1.0, cost_bps=10.0) == pytest.approx(0.0010)


def test_cost_per_period_scales_linearly_with_turnover():
    assert cost_per_period(0.5, cost_bps=10.0) == pytest.approx(0.0005)
    assert cost_per_period(2.0, cost_bps=10.0) == pytest.approx(0.0020)


def test_cost_per_period_zero_turnover_is_free():
    assert cost_per_period(0.0, cost_bps=25.0) == 0.0


def test_net_return_subtracts_cost():
    gross = 0.05
    turnover = 0.5
    bps = 10.0
    expected = gross - (turnover * bps / 10_000.0)
    assert net_return(gross, turnover, bps) == pytest.approx(expected)


def test_net_return_equals_gross_when_no_turnover():
    assert net_return(0.03, 0.0, 10.0) == pytest.approx(0.03)


def test_higher_bps_costs_more():
    lo = net_return(0.02, 1.0, cost_bps=5.0)
    hi = net_return(0.02, 1.0, cost_bps=50.0)
    assert hi < lo
