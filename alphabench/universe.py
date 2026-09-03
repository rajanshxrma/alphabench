"""Equity universe definition.

Mirrors the multi-exchange spirit of EquiFlow (github.com/rajanshxrma/equiflow),
which covers US, UK (LSE) and German (Xetra) names via Stooq. AlphaBench needs a
cross-sectional universe wide enough to form meaningful quintile portfolios, so it
extends past EquiFlow's original nine tickers to 42 liquid large caps while keeping
the same three EquiFlow anchor names per exchange (AAPL/MSFT/JPM, VOD/BP/HSBA,
SAP/SIE/BAS) for continuity.

Tickers use Yahoo Finance suffix conventions: no suffix for US primary listings,
``.L`` for London Stock Exchange, ``.DE`` for Xetra (Germany).
"""

from __future__ import annotations

# (ticker, exchange) pairs. Exchange codes: US, UK, DE.
UNIVERSE: list[tuple[str, str]] = [
    # US - 36 large caps across sectors
    ("AAPL", "US"), ("MSFT", "US"), ("JPM", "US"), ("XOM", "US"), ("JNJ", "US"),
    ("PG", "US"), ("KO", "US"), ("WMT", "US"), ("DIS", "US"), ("HD", "US"),
    ("V", "US"), ("MA", "US"), ("UNH", "US"), ("PFE", "US"), ("CVX", "US"),
    ("BAC", "US"), ("INTC", "US"), ("CSCO", "US"), ("VZ", "US"), ("T", "US"),
    ("MRK", "US"), ("ABT", "US"), ("CRM", "US"), ("ORCL", "US"), ("IBM", "US"),
    ("GE", "US"), ("CAT", "US"), ("BA", "US"), ("MCD", "US"), ("NKE", "US"),
    ("PEP", "US"), ("COST", "US"), ("ADBE", "US"), ("QCOM", "US"), ("TXN", "US"),
    ("HON", "US"),
    # UK - London Stock Exchange (same anchor names as EquiFlow)
    ("VOD.L", "UK"), ("BP.L", "UK"), ("HSBA.L", "UK"),
    # DE - Xetra (same anchor names as EquiFlow)
    ("SAP.DE", "DE"), ("SIE.DE", "DE"), ("BAS.DE", "DE"),
]

TICKERS: list[str] = [t for t, _ in UNIVERSE]
EXCHANGE_OF: dict[str, str] = dict(UNIVERSE)
