# AlphaBench

AlphaBench compares three equity signals using the same monthly long/short quintile
backtest on 42 US, UK and German large caps. At **10 basis points per unit of one-way
turnover**, 12–1 momentum was the only strategy with positive net Sharpe in the saved
run.

| Signal | Score at rebalance | Mean rank IC | Gross Sharpe | Net Sharpe | One-way turnover/month |
|---|---|---:|---:|---:|---:|
| 12–1 momentum | Price return from 252 to 21 observations ago | 0.020 | 0.202 | 0.170 | 45% |
| Five-day reversal | Negative return over the last five observations | 0.009 | 0.034 | −0.082 | 152% |
| Dividend yield | Trailing 365-day ex-date dividends divided by the closing price | −0.043 | −0.613 | −0.623 | 15% |
| Random control | Uniform random scores with seed 42 | −0.007 | −0.352 | −0.536 | 156% |

The [report](results/report.json) covers 140 monthly periods with rebalance dates from
January 2015 through August 2026. The reversal strategy's small positive gross Sharpe
turns negative after costs. Its compounded return moves from −7.7% gross to −25.5%
net. Dividend yield has negative gross Sharpe and negative rank IC, even with the
lowest turnover of the three signals. The IC values are small in this universe, and
the random control provides a reference for their magnitude.

[A permutation test](scripts/permutation_test.py) asks whether a mean IC that size could be
luck. It hands each ticker another ticker's score history, 10,000 times, and compares.
Dividend yield's negative IC is unlikely to be chance (p = 0.008). Momentum's (p = 0.18) and
reversal's (p = 0.47) can't be told apart from it, so momentum's positive net Sharpe is not
evidence of an edge. The numbers are in
[results/permutation_test.json](results/permutation_test.json).

## Audit a monthly rebalance

1. [Build the signal panel](alphabench/signals.py). Pivot the closes onto the
   combined exchange calendar and carry forward the last available close across gaps.
   On the last date present each month, compute the scores from prices and dividends
   through that date. Measure forward returns from that close to the next rebalance
   close.
2. [Form the portfolio](alphabench/backtest.py). Give the top quintile equal weights
   totaling +100% of NAV and the bottom quintile equal weights totaling −100%. The
   middle ranks have zero weight. Calculate gross return as the weighted sum of the
   forward price returns. IC is Spearman's rank correlation between the signal and
   forward return across eligible names.
3. [Charge turnover](alphabench/costs.py). One-way turnover is half the sum of the
   absolute weight changes across names. Multiply it by 0.001 and subtract the result
   from gross return. The backtester annualizes monthly Sharpe with `sqrt(12)` and a
   zero risk-free rate.

For example, the [first reversal row](results/periods/mean_reversion_5d.csv) starts
from zero positions and trades one unit of one-way turnover. Its gross return of
0.543% becomes 0.443% after the 10 bp charge. The
[momentum CSV](results/periods/momentum_12_1.csv) also makes its warm-up visible.
Early rows are flat while the price lookback is unavailable, and those rows are
included in the summary.

The result depends on a fixed list of names, one sample, month-end closing prices and
a single assumed cost rate. The backtest has survivorship risk and prices fills at the
closes used to form signals. It models local price returns and omits dividend cash
flows, FX conversion, borrow fees, and sector or beta controls. The dividend signal
uses historical ex-dates and measures payout yield. Reversal is held at the common
monthly frequency, so this result does not measure a daily or weekly version of that
signal.

## Reproduce the report from frozen prices

From the checked-out repo with Python 3.10 or newer:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"

python scripts/generate_report.py
python -m pytest -v
```

The [report script](scripts/generate_report.py) reads the committed
[Parquet panel](data/raw/panel.parquet) and writes both the aggregate JSON and the
[per-signal CSVs](results/periods). The panel contains 123,293 daily rows from
2015-01-02 through 2026-09-01. It uses [Yahoo Finance](https://finance.yahoo.com/)
data fetched through [yfinance](https://github.com/ranaroussi/yfinance). The
[universe](alphabench/universe.py) includes the six UK and German tickers also used in
[EquiFlow](https://github.com/rajanshxrma/equiflow).

To rebuild the panel from the committed per-ticker cache, run
`python scripts/fetch_data.py`. Pass `--force --start 2015-01-01` to fetch fresh
history and replace the cache and panel. The supplied dates apply to fetched
histories. Cached histories are reused in full by default.

The [CI matrix](.github/workflows/ci.yml) runs on Python 3.11 and 3.12. The
[integration tests](tests/integration/test_pipeline.py) run on a frozen 10-ticker
fixture, and the [property tests](tests/property/test_random_signal_sanity.py) check
that mean random-signal IC stays near zero across seeds. The [Dockerfile](Dockerfile)
runs the same pytest suite by default.

```bash
docker build -t alphabench .
docker run --rm alphabench
```

If this was useful to you, a star on the repo helps other people find it.

[MIT license](LICENSE)
