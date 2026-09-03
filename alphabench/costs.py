"""Transaction cost model.

Fixed-bps-per-unit-turnover model: every unit of portfolio turnover (buying or
selling a fraction of NAV) costs a fixed number of basis points, applied against
the traded notional. This is the standard simplifying assumption used across
academic factor-replication work when real broker-level fee schedules aren't
available -- e.g. Novy-Marx & Velikov (2016), "A Taxonomy of Anomalies and
Their Trading Costs", assume comparable fixed per-side cost bands (10-40+ bps
depending on liquidity tier) for US large caps. AlphaBench uses **10 bps
(0.10%) per unit of one-way turnover** as its baseline, representative of
liquid large-cap execution costs (bid-ask spread + modest market impact). This
is a assumption, not a fitted/estimated number, and is stated here explicitly
so every net-of-cost figure in this project traces back to it.
"""

from __future__ import annotations

DEFAULT_COST_BPS = 10.0


def cost_per_period(turnover: float, cost_bps: float = DEFAULT_COST_BPS) -> float:
    """Cost (as a fraction of NAV) charged for one period's turnover.

    ``turnover`` is one-way turnover: the fraction of the portfolio's gross
    notional that was bought or sold this period (see backtest.turnover for the
    exact definition). Cost = turnover * cost_bps / 10,000.
    """
    return turnover * (cost_bps / 10_000.0)


def net_return(gross_return: float, turnover: float, cost_bps: float = DEFAULT_COST_BPS) -> float:
    return gross_return - cost_per_period(turnover, cost_bps)
