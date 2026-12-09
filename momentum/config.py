"""Central configuration for the momentum screener and backtest.

Every number a reader might want to challenge lives here, so the rules on the
published page and the rules in the backtest cannot drift apart.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DOCS = ROOT / "docs"
DATA.mkdir(exist_ok=True)
DOCS.mkdir(exist_ok=True)

# NSE constituent files. The union of these three is the candidate pool: a name
# that has since fallen out of the NIFTY 500 is almost always still inside Total
# Market 750 or Microcap 250, so the pool captures the dropouts that a
# current-500-only backtest silently deletes.
NSE_INDEX_CSVS = {
    "nifty500": "https://nsearchives.nseindia.com/content/indices/ind_nifty500list.csv",
    "totalmarket": "https://nsearchives.nseindia.com/content/indices/ind_niftytotalmarket_list.csv",
    "microcap250": "https://nsearchives.nseindia.com/content/indices/ind_niftymicrocap250_list.csv",
}

EQUITY_LIST_CSV = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"

BENCHMARK = "^CRSLDX"        # NIFTY 500 total-return-ish price index on Yahoo
BENCHMARK_NAME = "NIFTY 500"

TRADING_DAYS = 252


@dataclass(frozen=True)
class Rules:
    """The screening ruleset: risk-adjusted momentum.

    For each lookback L in ``lookbacks`` (6 and 12 months by default):

        ratio_L = (return from t-L to t-skip) / annualised daily volatility

    Each ratio is z-scored across the eligible universe on the rebalance date and
    the z-scores are averaged. The skip-month avoids the well-documented
    short-term reversal effect; the vol divisor stops the ranking being
    dominated by a handful of violently volatile names; blending 6 and 12 months
    makes the ranking less dependent on a single lookback.
    """

    lookbacks: tuple = (126, 252)     # 6 and 12 months, in trading days
    skip_days: int = 21               # skip the most recent month
    vol_days: int = 252               # window for annualised volatility
    vol_adjust: bool = True           # False = raw momentum (an ablation)
    sma_days: int = 200               # stock-level trend filter
    max_daily_move: float = 0.15      # reject news-spike momentum
    spike_window: int = 252           # window the spike test is applied over
    turnover_days: int = 20
    min_turnover_cr: float = 5.0      # Rs crore, 20-day average traded value
    min_price: float = 10.0
    min_history_days: int = 300       # need enough bars to score at all
    stop_loss_pct: float = 0.08       # illustrative protective stop below entry


# Per-side cost on traded value, in bps, for delivery trades on NSE.
COST_BREAKDOWN_BPS = {
    "stt": 10.0,             # Securities Transaction Tax, 0.1% on buy and sell
    "stamp_duty": 1.5,       # 0.015% on buys (charged on both sides here)
    "exchange_sebi_gst": 0.5,  # exchange turnover fee, SEBI fee, GST on fees
    "slippage": 18.0,        # spread and impact allowance for mid caps
}


@dataclass(frozen=True)
class PortfolioSpec:
    n_hold: int = 25
    rebalance: str = "ME"             # month-end
    weighting: str = "equal"
    cost_bps: float = sum(COST_BREAKDOWN_BPS.values())   # 30 bps per side
    universe_top_n: int = 500         # point-in-time "NIFTY 500" by market cap
    # Rank buffer: a stock already held is kept while it still ranks within the
    # top ``buffer_rank``; only the freed slots are filled from the top of the
    # list. Set it to n_hold (or less) to switch the buffer off.
    buffer_rank: int = 40
    # Market-regime filter: if the benchmark closes below its own 200-day
    # moving average on the rebalance date, the portfolio moves to cash for the
    # month.
    regime_filter: bool = True
    regime_sma_days: int = 200


@dataclass(frozen=True)
class Backtest:
    # Prices start early enough to have 12 months of lookback plus 300 bars of
    # history before the first rebalance in January 2011.
    price_start: str = "2009-06-01"
    shares_start: str = "2009-06-01"
    start: str = "2011-01-01"
    # Everything before this date is in-sample, everything from it out-of-sample.
    oos_start: str = "2019-01-01"
    # Keep the default moving so unattended daily runs never go stale.
    end: str = field(default_factory=lambda: date.today().isoformat())
    n_random_portfolios: int = 200    # Monte Carlo null: random portfolios
    n_random_split: int = 60          # random portfolios per in/out-of-sample half
    # Keep the random-null comparison reproducible across daily screen refreshes.
    seed: int = 20260905


RULES = Rules()
PORTFOLIO = PortfolioSpec()
BT = Backtest()


def as_dict() -> dict:
    return {"rules": asdict(RULES), "portfolio": asdict(PORTFOLIO), "backtest": asdict(BT),
            "cost_breakdown_bps": dict(COST_BREAKDOWN_BPS)}
