"""Monthly-rebalanced, equal-weight momentum backtest with costs.

Mechanics
  * Rebalance on the last trading day of each month.
  * Market-regime filter: if the benchmark is below its own 200-day moving
    average on the rebalance date, sell everything and sit in cash for the month.
  * Otherwise rank the point-in-time NIFTY 500 by the screener's score and hold
    the top N, equal weight. A rank buffer keeps a name already held as long as
    it still ranks inside the top ``buffer_rank``, which cuts turnover.
  * Between rebalances the book is marked to market daily and the weights drift
    with prices; the next rebalance trades from the drifted weights.
  * Costs are charged at each rebalance: per-side bps on the sum of absolute
    weight changes (buys plus sells), covering STT, stamp duty, exchange fees
    and slippage.

Signals are computed from data up to and including the rebalance close and the
portfolio is assumed to be established at that same close. That is a one-bar
optimism; the 30 bps/side cost assumption is set to offset it, and the
robustness runs push costs to 50 and 100 bps.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import PORTFOLIO
from .screen import Factors
from .universe import members_on


def rebalance_dates(index: pd.DatetimeIndex, start: str, end: str, freq: str = "ME"):
    """Last trading day of each period inside [start, end]."""
    idx = index[(index >= pd.Timestamp(start)) & (index <= pd.Timestamp(end))]
    return list(pd.Series(idx, index=idx).resample(freq).last().dropna())


def market_regime(bench: pd.Series | None, sma_days: int = 200) -> pd.Series | None:
    """True on days the benchmark closes above its own ``sma_days`` average."""
    if bench is None or not len(bench):
        return None
    bench = bench.dropna()
    sma = bench.rolling(sma_days, min_periods=sma_days).mean()
    return (bench > sma).where(sma.notna())


def risk_on(regime: pd.Series | None, date: pd.Timestamp) -> bool:
    """Regime on ``date``, using the last benchmark close on or before it.

    Unknown (no benchmark yet, or not enough history for the average) counts
    as risk-on, so the filter can only ever take the strategy *out* of the
    market on evidence.
    """
    if regime is None:
        return True
    past = regime.loc[:date].dropna()
    return bool(past.iloc[-1]) if len(past) else True


def universe_on(factors: Factors, mcap: pd.DataFrame, date: pd.Timestamp,
                top_n: int) -> pd.Index:
    """Point-in-time index membership, with the traded-value fallback."""
    return members_on(mcap, date, top_n, fallback=factors.adv_cr.loc[date])


def select_with_buffer(ranked: pd.DataFrame, held: pd.Index, n_hold: int,
                       buffer_rank: int) -> list:
    """Top ``n_hold`` names, keeping incumbents that still rank <= buffer_rank."""
    if ranked.empty:
        return []
    keep = [s for s in ranked.index[:max(buffer_rank, n_hold)] if s in held]
    keep = keep[:n_hold]
    fill = [s for s in ranked.index if s not in keep][:n_hold - len(keep)]
    # Order by rank so the holdings log reads best-first.
    return sorted(keep + fill, key=list(ranked.index).index)


def run(factors: Factors, mcap: pd.DataFrame, start: str, end: str,
        spec=PORTFOLIO, selector=None, bench: pd.Series | None = None) -> dict:
    """Run the backtest. ``selector`` overrides stock picking (used by the null).

    ``bench`` is the benchmark price series used by the regime filter; the
    random-portfolio null gets the same filter, so it is in cash in exactly the
    same months and only the stock choice differs.
    """
    close = factors.close
    dates = rebalance_dates(close.index, start, end, spec.rebalance)
    if len(dates) < 2:
        raise ValueError("not enough rebalance dates")

    regime = market_regime(bench, spec.regime_sma_days) if spec.regime_filter else None
    cost_frac = spec.cost_bps / 10_000.0

    weights = pd.Series(dtype=float)          # drifted book going into the rebalance
    eq = 1.0
    vals, idx = [1.0], [dates[0]]
    holdings_log, trades_log = [], []

    for i, d in enumerate(dates[:-1]):
        nxt = dates[i + 1]
        invested = risk_on(regime, d)
        ranked = pd.DataFrame()

        if not invested:
            picks = []
        else:
            universe = universe_on(factors, mcap, d, spec.universe_top_n)
            if selector is None:
                ranked = factors.rank_on(d, universe=universe)
                picks = select_with_buffer(ranked, weights.index, spec.n_hold,
                                           spec.buffer_rank)
            else:
                picks = selector(d, factors, universe, spec)

        target = (pd.Series(1.0 / len(picks), index=picks) if picks
                  else pd.Series(dtype=float))

        prev_held = set(weights.index)
        # Cost on the change from the drifted book to the new target.
        allnames = target.index.union(weights.index)
        turn = float((target.reindex(allnames).fillna(0)
                      - weights.reindex(allnames).fillna(0)).abs().sum())
        cost = turn * cost_frac
        eq *= (1.0 - cost)

        seg_idx = close.loc[d:nxt].index
        if picks:
            seg = close.loc[d:nxt, picks]
            # A name that stops trading mid-segment holds its last observed value.
            rel = seg.divide(seg.iloc[0], axis=1).ffill()
            path = (rel * target).sum(axis=1, min_count=1)
            drifted = target * rel.iloc[-1]
            weights = drifted / drifted.sum()
        else:
            path = pd.Series(1.0, index=seg_idx)          # cash, no return
            weights = pd.Series(dtype=float)

        for ts, v in path.items():
            if ts == d:
                continue
            vals.append(eq * float(v)); idx.append(ts)
        seg_ret = float(path.iloc[-1]) - 1.0
        eq *= (1.0 + seg_ret)

        trades_log.append({
            "date": d, "n": len(picks), "invested": invested, "turnover": turn,
            "cost": cost, "seg_ret": seg_ret,
            "entered": len(set(picks) - prev_held),
            "exited": len(prev_held - set(picks)),
        })
        if selector is None and picks:
            snap = ranked.loc[picks].copy()
            snap["date"] = d
            snap["symbol"] = [s.replace(".NS", "") for s in snap.index]
            holdings_log.append(snap)

    daily = pd.Series(vals, index=pd.DatetimeIndex(idx), name="equity").sort_index()
    curve = daily.reindex(pd.DatetimeIndex(dates)).ffill()
    trades = pd.DataFrame(trades_log)
    return {
        "curve": curve,
        "daily": daily,
        "trades": trades,
        "holdings": pd.concat(holdings_log) if holdings_log else pd.DataFrame(),
        "dates": dates,
    }


# ------------------------------------------------------------------ random null

def random_selector(seed: int):
    """Pick N names at random from the eligible point-in-time universe.

    This is the Monte Carlo benchmark that matters. In a mid/small-heavy
    universe an equal-weight basket of random stocks beats the cap-weighted
    index handily, so 'beat the NIFTY 500' is a low bar. The question is
    whether the ruleset beats a coin flip drawn from the same universe -- which
    also has the same survivorship profile, so any bias left in the universe
    lifts the random portfolios just as much as the strategy.
    """
    rng = np.random.default_rng(seed)

    def sel(date, factors, universe, spec):
        mask = factors.eligible(date)
        names = mask[mask].index.intersection(universe)
        if len(names) == 0:
            return []
        k = min(spec.n_hold, len(names))
        return list(rng.choice(np.array(names), size=k, replace=False))

    return sel
