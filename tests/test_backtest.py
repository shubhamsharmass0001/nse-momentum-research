"""Mechanics: rank buffer, costs, weight drift, regime-to-cash, the null."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from momentum import backtest as bt
from momentum.config import PORTFOLIO, RULES
from momentum.screen import Factors
from momentum.universe import market_cap_panel, members_on

SPEC = replace(PORTFOLIO, n_hold=10, universe_top_n=40)
RULES_T = replace(RULES, min_turnover_cr=0.0, max_daily_move=1.0)


def test_default_config_matches_the_strategy():
    assert RULES.lookbacks == (126, 252)
    assert RULES.vol_adjust
    assert PORTFOLIO.n_hold == 25
    assert PORTFOLIO.cost_bps == pytest.approx(30.0)
    assert PORTFOLIO.regime_filter and PORTFOLIO.regime_sma_days == 200
    assert PORTFOLIO.buffer_rank > PORTFOLIO.n_hold


def test_rank_buffer_keeps_incumbents_inside_buffer():
    ranked = pd.DataFrame({"score": np.arange(10, 0, -1)}, index=list("ABCDEFGHIJ"))
    # Held: B (rank 2), F (rank 6), J (rank 10). n=3, buffer=6 -> keep B, F; fill A.
    picks = bt.select_with_buffer(ranked, pd.Index(["B", "F", "J"]), n_hold=3, buffer_rank=6)
    assert picks == ["A", "B", "F"]
    # Buffer off (buffer_rank <= n_hold) -> plain top 3.
    assert bt.select_with_buffer(ranked, pd.Index(["F"]), 3, 3) == ["A", "B", "C"]


def test_rank_buffer_reduces_turnover(market):
    close, volume, shares, bench = market
    f = Factors(close, volume, RULES_T)
    m = market_cap_panel(close, shares)
    s, e = close.index[350], close.index[-1]
    t_buf = bt.run(f, m, s, e, spec=replace(SPEC, buffer_rank=20))["trades"]["turnover"]
    t_off = bt.run(f, m, s, e, spec=replace(SPEC, buffer_rank=10))["trades"]["turnover"]
    assert t_buf.iloc[1:].mean() < t_off.iloc[1:].mean()


def test_costs_are_turnover_times_bps(market):
    close, volume, shares, _ = market
    f = Factors(close, volume, RULES_T)
    m = market_cap_panel(close, shares)
    tr = bt.run(f, m, close.index[350], close.index[-1], spec=SPEC)["trades"]
    np.testing.assert_allclose(tr["cost"], tr["turnover"] * SPEC.cost_bps / 1e4)
    # Day one: buy a full book from cash -> turnover 1.0 (one side).
    assert tr["turnover"].iloc[0] == pytest.approx(1.0)


def test_weights_drift_between_rebalances():
    idx = pd.bdate_range("2020-01-01", periods=400)
    close = pd.DataFrame({"A.NS": np.linspace(100, 300, 400),     # +200%
                          "B.NS": np.full(400, 100.0)}, index=idx)  # flat
    vol = close * 0 + 1e7
    f = Factors(close, vol, replace(RULES_T, min_history_days=1, sma_days=2,
                                    lookbacks=(126,), vol_adjust=False))
    pick_both = lambda d, fa, u, sp: ["A.NS", "B.NS"]              # noqa: E731
    shares = pd.DataFrame({"A.NS": [1.0], "B.NS": [1.0]}, index=idx[:1])
    spec = replace(SPEC, n_hold=2, universe_top_n=2, regime_filter=False)
    tr = bt.run(f, market_cap_panel(close, shares), idx[300], idx[-1],
                spec=spec, selector=pick_both)["trades"]
    # Same target every month, but A outgrows B, so rebalancing back to 50/50
    # must trade a little each month instead of nothing.
    assert (tr["turnover"].iloc[1:] > 0).all()
    assert (tr["turnover"].iloc[1:] < 0.2).all()


def test_regime_filter_moves_to_cash(market):
    close, volume, shares, bench = market
    f = Factors(close, volume, RULES_T)
    m = market_cap_panel(close, shares)
    # A benchmark that crashes halfway: below its 200-DMA for the second half.
    crash = bench.copy()
    crash.iloc[700:] = crash.iloc[700:] * 0.3
    res = bt.run(f, m, close.index[350], close.index[-1], spec=SPEC, bench=crash)
    tr = res["trades"]
    out = tr[~tr["invested"]]
    assert len(out) > 0 and (out["n"] == 0).all() and (out["seg_ret"] == 0).all()
    # The month it goes to cash it sells the whole drifted book: turnover 1.0.
    first_out = out.index[0]
    assert tr.loc[first_out, "turnover"] == pytest.approx(1.0)
    # The equity curve is flat (no return) while in cash.
    d0, d1 = tr.loc[first_out + 1, "date"], tr.loc[first_out + 2, "date"]
    flat = res["daily"].loc[d0:d1]
    assert flat.nunique() == 1


def test_random_null_is_reproducible_and_inside_universe(market):
    close, volume, shares, _ = market
    f = Factors(close, volume, RULES_T)
    m = market_cap_panel(close, shares)
    d = bt.rebalance_dates(close.index, close.index[400], close.index[-1])[0]
    u = members_on(m, d, 20)
    a = bt.random_selector(1)(d, f, u, SPEC)
    b = bt.random_selector(1)(d, f, u, SPEC)
    assert a == b and set(a) <= set(u) and len(a) == SPEC.n_hold


def test_universe_fallback_fills_missing_share_counts():
    idx = pd.bdate_range("2020-01-01", periods=5)
    mcap = pd.DataFrame({"A": [5.0] * 5, "B": [np.nan] * 5, "C": [np.nan] * 5}, index=idx)
    adv = pd.Series({"A": 1.0, "B": 9.0, "C": 3.0})
    assert list(members_on(mcap, idx[-1], 2, fallback=adv)) == ["A", "B"]
    assert list(members_on(mcap, idx[-1], 2)) == ["A"]


def test_sparse_special_sessions_are_dropped(market):
    close, volume, _, _ = market
    c = close.copy()
    # A Saturday session where Yahoo has prices for only 2 names.
    sat = pd.Timestamp("2013-03-02")
    c.loc[sat] = np.nan
    c.loc[sat, c.columns[:2]] = 100.0
    c = c.sort_index()
    f = Factors(c, volume.reindex(c.index), RULES_T)
    assert sat not in f.close.index
    d = f.close.index[f.close.index > sat][5]
    # Without the fix the 200-day SMA would be NaN for every other name here.
    assert f.sma.loc[d].notna().sum() >= len(c.columns) - 2
