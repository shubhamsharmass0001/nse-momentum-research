"""The momentum ruleset: score, filters, ranking.

The rules, in one place:

    SCORE   for each lookback L in (6 months, 12 months):
                ratio_L = (return from t-L to t-1 month) / (annualised sigma, 252d)
            z-score each ratio across the eligible universe, then average the
            z-scores.

    FILTERS (a name must pass all of them to be rankable)
      1. Close > 200-day simple moving average          -- trade only uptrends
      2. No single-day move greater than 15% in the
         lookback window                                -- drop news-spike momentum
      3. 20-day average traded value > Rs 5 crore       -- must be exitable
      4. Close > Rs 10 and >= 300 bars of history       -- sanity
      5. Member of the point-in-time NIFTY 500          -- see universe.py

    RANK    = descending score; the top N become the portfolio (with a rank
              buffer for names already held -- see backtest.py).

The market-regime filter (benchmark above its own 200-day average) is applied
at the portfolio level in backtest.py, not here.

Everything is computed on a full price panel and only *then* sampled at
rebalance dates. Slicing the panel to the backtest window before computing
lookbacks would leave the first year uninvestable -- a mistake worth naming.
Every panel below uses only data up to and including its own row, which
tests/test_no_lookahead.py checks.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import RULES, TRADING_DAYS


def _zscore(s: pd.Series) -> pd.Series:
    sd = s.std(ddof=0)
    if not np.isfinite(sd) or sd < 1e-12:
        return s * 0.0
    return (s - s.mean()) / sd


def drop_sparse_days(close: pd.DataFrame, min_frac: float = 0.5) -> pd.DatetimeIndex:
    """Dates to keep: drop rows where far fewer names have a price than usual.

    Yahoo returns rows for NSE's occasional Saturday/special sessions (e.g. three
    dates in 2012) with prices for only a handful of names. One such row puts a
    NaN into every other name's 200-day window and blanks the whole market's
    moving average for 200 days. A row is dropped when its count of prices is
    under ``min_frac`` of the largest count over the previous 10 rows -- a
    trailing test, so the decision never depends on later data.
    """
    n = close.notna().sum(axis=1)
    ref = n.rolling(10, min_periods=1).max().shift(1)
    keep = ~(n < min_frac * ref)
    return close.index[keep.values]


class Factors:
    """Precomputed daily factor panels, aligned on the price panel's index."""

    def __init__(self, close: pd.DataFrame, volume: pd.DataFrame, rules=RULES):
        self.rules = rules
        keep = drop_sparse_days(close)
        close = close.loc[keep]
        volume = volume.reindex(keep)
        self.close = close
        r = rules

        daily_ret = close.pct_change(fill_method=None)

        # Annualised volatility of daily returns.
        self.vol = daily_ret.rolling(r.vol_days, min_periods=r.vol_days // 2).std() \
            * np.sqrt(TRADING_DAYS)
        safe_vol = self.vol.where(self.vol > 1e-6)

        # L-month momentum skipping the latest month: price at t-skip over t-L.
        px_skip = close.shift(r.skip_days)
        self.mom = {L: px_skip / close.shift(L) - 1.0 for L in r.lookbacks}
        # The score components: risk-adjusted (or raw, for the ablation).
        self.components = {L: (m / safe_vol if r.vol_adjust else m)
                           for L, m in self.mom.items()}

        # Filter inputs.
        self.sma = close.rolling(r.sma_days, min_periods=r.sma_days).mean()
        self.max_move = daily_ret.abs().rolling(r.spike_window,
                                                min_periods=r.spike_window // 2).max()
        turnover = close * volume                       # rupees traded
        self.turnover_cr = turnover.rolling(
            r.turnover_days, min_periods=r.turnover_days).mean() / 1e7   # -> Rs crore
        # One-year average traded value: the universe fallback for names that
        # have prices but no share count yet (see universe.members_on).
        self.adv_cr = turnover.rolling(TRADING_DAYS, min_periods=60).mean() / 1e7
        self.bars = close.notna().cumsum()

        # Reference returns used for reporting, not for ranking.
        self.ret_12_1 = close.shift(r.skip_days) / close.shift(TRADING_DAYS) - 1.0
        self.ret_6_1 = close.shift(r.skip_days) / close.shift(126) - 1.0
        self.ret_6m = close / close.shift(126) - 1.0
        self.ret_3m = close / close.shift(63) - 1.0
        self.ret_12m = close / close.shift(TRADING_DAYS) - 1.0
        self.dd_from_high = close / close.rolling(TRADING_DAYS, min_periods=60).max() - 1.0

    # ------------------------------------------------------------------ per-date

    def eligible(self, date: pd.Timestamp) -> pd.Series:
        """Boolean mask of names passing every filter on ``date``."""
        r = self.rules
        row = lambda panel: panel.loc[date]      # noqa: E731 - local shorthand
        px = row(self.close)
        mask = (
            px.notna()
            & (px > r.min_price)
            & (px > row(self.sma))
            & (row(self.max_move) <= r.max_daily_move)
            & (row(self.turnover_cr) > r.min_turnover_cr)
            & (row(self.bars) >= r.min_history_days)
        )
        for comp in self.components.values():
            mask &= row(comp).notna()
        return mask

    def score_on(self, date: pd.Timestamp, names: pd.Index) -> pd.Series:
        """Average of the cross-sectional z-scores of each score component."""
        zs = [_zscore(comp.loc[date, names]) for comp in self.components.values()]
        return sum(zs) / len(zs)

    def rank_on(self, date: pd.Timestamp, universe: pd.Index | None = None,
                n: int | None = None) -> pd.DataFrame:
        """Ranked table of candidates on ``date``, best first."""
        mask = self.eligible(date)
        if universe is not None:
            mask &= pd.Series(mask.index.isin(universe), index=mask.index)
        names = mask[mask].index
        if not len(names):
            return pd.DataFrame()

        out = pd.DataFrame({
            "score": self.score_on(date, names),
            "ret_12_1": self.ret_12_1.loc[date, names],
            "ret_6_1": self.ret_6_1.loc[date, names],
            "vol": self.vol.loc[date, names],
            "ret_12m": self.ret_12m.loc[date, names],
            "ret_6m": self.ret_6m.loc[date, names],
            "ret_3m": self.ret_3m.loc[date, names],
            "close": self.close.loc[date, names],
            "turnover_cr": self.turnover_cr.loc[date, names],
            "pct_off_52w_high": self.dd_from_high.loc[date, names],
        }).sort_values("score", ascending=False, kind="mergesort")
        out.insert(0, "rank", range(1, len(out) + 1))
        return out.head(n) if n else out
