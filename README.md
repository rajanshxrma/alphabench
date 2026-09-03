# AlphaBench

Systematic cross-sectional equity signal research and vectorized backtesting engine.

[![CI](https://github.com/rajanshxrma/alphabench/actions/workflows/ci.yml/badge.svg)](https://github.com/rajanshxrma/alphabench/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

## Why This Exists

Most "quant backtest" portfolio projects show only the signal that worked. AlphaBench
runs three classic cross-sectional equity signals — momentum, short-horizon mean
reversion, and a dividend-yield value proxy — through the same vectorized long/short
engine, on the same 42-name US/UK/German universe, over the same 2015–2026 window, and
reports what actually happened net of a real transaction-cost assumption. One signal
survives costs. Two don't, for two different and instructive reasons. That's the point:
a backtesting engine is only useful if it will tell you when your idea doesn't work, not
just when it does.

This project was built to close a specific gap: hands-on, end-to-end systematic signal
research infrastructure (ingestion → signal construction → vectorized portfolio
formation → cost-aware performance attribution) for graduate rotational quant roles at
systematic trading firms.

## Data

- **Source**: [Yahoo Finance](https://finance.yahoo.com) via the [`yfinance`](https://github.com/ranaroussi/yfinance)
  library — real daily OHLCV and actual historical ex-dividend dates, not synthetic data.
- **Universe**: 42 liquid large-cap equities across three developed exchanges —
  36 US names, 3 London Stock Exchange names (`VOD.L`, `BP.L`, `HSBA.L`), 3 Xetra names
  (`SAP.DE`, `SIE.DE`, `BAS.DE`). The multi-exchange shape and the six non-US anchor
  tickers deliberately mirror [EquiFlow](https://github.com/rajanshxrma/equiflow),
  a prior Stooq-based ingestion project by the same author, extended here to a universe
  wide enough (42 vs. 9 names) to form meaningful quintile portfolios.
- **Range**: 2015-01-02 to 2026-09-01, 123,293 raw daily rows.
- **Why not Stooq**: EquiFlow's own extractor documents that Stooq's CSV export
  (`stooq.com/q/d/l/`) now sits behind a client-side JavaScript proof-of-work challenge.
  We re-verified this directly (2026-09-02) before choosing a data source for this
  project — a plain GET returns a page requiring a SHA-256 hash puzzle solved and
  POSTed to `/__verify` before the real CSV is served. That's solvable, but fragile and
  liable to change without notice. Since the project spec explicitly allows either
  source ("real Stooq/yfinance equities data"), AlphaBench uses `yfinance` for
  stability, while reusing EquiFlow's *ingestion pattern* — fetch each symbol's full
  history in one request, cache to disk, never re-hit the network for cached data — in
  [`alphabench/ingest.py`](alphabench/ingest.py). AlphaBench does not import or depend
  on EquiFlow's code at runtime.
- **Caching**: every ticker is cached as its own Parquet file under `data/cache/`
  (committed to this repo — ~5 MB, small enough to check in directly) so the pipeline
  runs with zero network access after the first fetch. A frozen 10-ticker,
  2016–2019 subset is additionally committed at `tests/fixtures/panel_fixture.parquet`
  for deterministic, network-free CI.
- **Value proxy caveat**: earnings-based value proxies (P/E, earnings yield) need
  point-in-time historical fundamentals, which free APIs don't reliably provide —
  using *today's* trailing P/E applied to *past* dates would be look-ahead bias. Instead
  AlphaBench uses trailing-twelve-month **dividend yield**, built from real historical
  ex-dividend dates, so it's point-in-time correct by construction (see
  [`alphabench/signals.py`](alphabench/signals.py)).

## Quickstart

```bash
git clone https://github.com/rajanshxrma/alphabench.git
cd alphabench
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# Run all three test layers (unit + integration + property) against the
# committed fixture data -- no network access needed
pytest -v

# Regenerate results/report.json from the committed cached universe data
python scripts/generate_report.py

# (Optional) refresh the cache from Yahoo Finance with today's data
python scripts/fetch_data.py --start 2015-01-01
```

Or with Docker:

```bash
docker build -t alphabench .
docker run --rm alphabench          # runs the full test suite
```

## Results

Full numbers: [`results/report.json`](results/report.json) — every figure below is
copied directly from that file (140 monthly rebalances, 2015-01-30 to 2026-08-31,
equal-weighted long/short quintile portfolios, 10 bps fixed cost per unit of one-way
turnover, per-period detail in `results/periods/*.csv`).

| Signal | Mean IC | Gross Sharpe | Net Sharpe | Avg. Turnover/mo | Survives costs? |
|---|---:|---:|---:|---:|:---:|
| `momentum_12_1` (12-1 month) | 0.020 | 0.202 | **0.170** | 45% | **Yes** |
| `mean_reversion_5d` (short reversal) | 0.009 | 0.034 | **-0.082** | 152% | **No** |
| `value_div_yield` (TTM div. yield) | -0.043 | -0.613 | -0.623 | 15% | No (fails gross too) |
| `random_baseline` (sanity check) | -0.007 | -0.352 | -0.536 | 156% | — (uninformative by construction) |

**The honest finding:** only `momentum_12_1` has positive Sharpe both gross and net of
costs (0.202 → 0.170). The other two real signals fail, for different reasons:

- **`mean_reversion_5d` evaporates from turnover, not from being wrong.** Gross Sharpe
  is weakly positive (0.034) — a real, if tiny, edge. But because the signal reranks
  completely every month (average turnover 152%/month — the entire long and short legs
  turn over more than once), the 10 bps cost model drags it to **-0.082 net Sharpe**
  and a **-25.5% net cumulative return** over the sample vs. -7.7% gross. This is the
  single most useful negative result in this project: a fast-decaying signal
  implemented at the wrong (monthly) rebalance frequency looks tradeable gross and is
  not tradeable net. A real desk would either rebalance this daily/weekly at much lower
  per-trade cost, or not trade it at monthly frequency at all.
- **`value_div_yield` fails outright, gross and net.** Negative IC (-0.043) and negative
  Sharpe both before and after costs (-0.61 → -0.62). High-dividend-yield names
  underperformed the universe median through this specific 2015–2026, growth-led
  sample — the opposite of the classical value premium reported in longer-sample
  academic literature. This is reported as-is: the proxy, universe, and period
  combination tested here does not reproduce a value premium. See Limitations for why
  this specific proxy (rather than an earnings multiple) was used.
- **Sanity check**: the `random_baseline` signal (i.i.d. uniform noise, no real
  information) has mean IC of -0.007 — near zero, as it must. All three real signals'
  ICs are of a similar order of magnitude to this noise floor (0.009 to -0.043 vs.
  random's -0.007), which is itself an honest finding about how weak these classic
  single-name-level daily-data signals are on a 42-name universe — see Limitations.

## How It Works

```
data/cache/*.parquet (per-ticker OHLCV + dividends, cached from yfinance)
        │
        ▼
alphabench/ingest.py       -- fetch/cache, long-format panel: date, ticker, exchange,
                               open, high, low, close, volume, dividend
        │
        ▼
alphabench/signals.py      -- pivot to wide close/dividend matrices; at each monthly
                               rebalance date, compute (per ticker, using only data up
                               to that date):
                                 momentum_12_1     = close[t-21]/close[t-252] - 1
                                 mean_reversion_5d  = -(close[t]/close[t-5] - 1)
                                 value_div_yield    = trailing-365-day dividends / close[t]
                               plus the realized fwd_return to the next rebalance date
        │
        ▼
alphabench/backtest.py     -- per rebalance date: rank names by signal score, go long
                               the top quintile / short the bottom quintile (equal
                               weighted, dollar-neutral), compute turnover vs. the prior
                               period's weights, compute the period's Spearman IC
                               (signal vs. forward return, all eligible names)
        │
        ▼
alphabench/costs.py        -- cost = turnover * 10bps; net_return = gross_return - cost
        │
        ▼
scripts/generate_report.py -- aggregate to summary stats (mean IC, IC IR, annualized
                               Sharpe gross/net, avg turnover) -> results/report.json
```

**Signal definitions**, in full:

- `momentum_12_1`: classic Jegadeesh-Titman 12-month momentum with a 1-month skip —
  cumulative return from 252 trading days ago to 21 trading days ago. The skip month
  avoids contaminating the momentum signal with short-term reversal.
- `mean_reversion_5d`: negative 5-trading-day return. Names that just fell get scored
  higher (bet on a short-horizon bounce).
- `value_div_yield`: trailing-twelve-month dividend yield, computed from real historical
  ex-dividend dates summed over the trailing 365 calendar days, divided by the current
  price. Point-in-time correct — a rebalance on date *t* only ever sees dividends
  actually paid on or before *t*.

**Portfolio construction**: equal-weighted long/short quintiles. With 42 names, each
quintile leg holds ~8 names. Long leg sums to +100% NAV, short leg to -100% NAV, so
gross exposure is 200% (dollar-neutral). Long/short was chosen over long-only because
the universe is wide and liquid enough to support a clean 8-name split with realistic
shorting — see `results/report.json > portfolio_construction.rationale` for the exact
reasoning; a thinner universe would make long-only the honest choice instead.

**Cost model**: fixed 10 bps per unit of one-way turnover, where turnover is
`0.5 * Σ|w_t - w_(t-1)|` across all names. 10 bps is order-of-magnitude consistent with
academic large-cap-equity cost assumptions (e.g. Novy-Marx & Velikov, 2016) — it is an
assumption stated explicitly, not a number fitted to any real broker fee schedule.

**IC**: Spearman rank correlation between each period's signal score and that period's
forward return, computed across *all* eligible names that period (not just the two
extreme legs).

**Sharpe**: annualized as `mean(monthly_return) / std(monthly_return) * sqrt(12)`,
assuming a 0% risk-free rate — standard for a long/short, approximately market-neutral
strategy.

## Limitations & Roadmap

- **All three signals rebalance monthly**, for a consistent, comparable engine. This is
  almost certainly the wrong frequency for `mean_reversion_5d`, whose edge decays on a
  5-day horizon — implementing it at its natural (daily or weekly) frequency, with
  correspondingly lower per-trade cost from smaller position changes, is the highest-
  value next step and is exactly what the negative net-Sharpe result above is pointing
  at.
- **`value_div_yield` is a dividend-based proxy, not an earnings-based one.** Free data
  sources don't expose reliable point-in-time historical fundamentals (P/E, book value)
  without look-ahead bias; dividend history does not have this problem, which is why
  it was chosen. It is a narrower and more distortive value tranche (it can't
  distinguish "cheap" from "high-payout, low-growth") than a true earnings-yield value
  factor. Re-testing with a properly point-in-time fundamentals feed (e.g. a paid data
  vendor, or SEC EDGAR XBRL parsing for US names) is the natural next step.
- **No borrow cost / short availability modeling.** The 10 bps cost model applies
  identically to both legs; real short positions on some names would carry additional
  borrow costs not modeled here.
- **No position-level risk model.** Sector/country/beta neutrality of the long/short
  book isn't enforced or measured — a full portfolio-risk decomposition (e.g. exposure
  to a market or sector factor) is a natural extension.
- **Signal ICs are small relative to the random-signal noise floor** (see Results). This
  is itself a finding, not swept under the rug: single-name daily-data cross-sectional
  signals on a 42-name universe are genuinely weak and noisy — consistent with how hard
  real alpha research is, and a reason a larger universe (Russell 1000/3000-scale) and
  longer signal-combination work would be the natural next iteration.
- **Roadmap**: expand universe size (200+ names) for statistical power; add a signal-
  combination layer (rank-averaged multi-factor score); add a proper risk model; add
  weekly-rebalance variant of `mean_reversion_5d`; add a walk-forward parameter-
  stability check on quantile count and lookback windows.

## Development

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -v                        # all three test layers
pytest tests/unit -v             # signal math + cost model in isolation
pytest tests/integration -v      # full pipeline on committed fixture data
pytest tests/property -v         # random-signal IC-near-zero sanity check
python scripts/fetch_data.py     # refresh data/cache/ from Yahoo Finance
python scripts/generate_report.py  # regenerate results/report.json
```

CI (`.github/workflows/ci.yml`) runs the full test suite on GitHub-hosted runners
against Python 3.11 and 3.12, using only the committed fixture data — no network
access required.

## License

[MIT](LICENSE)
