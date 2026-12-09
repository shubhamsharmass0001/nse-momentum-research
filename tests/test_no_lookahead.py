"""Prove the strategy cannot see the future.

Two independent checks, each run on synthetic data (always) and on the cached
NSE data when it exists (``data/close.pkl``):

1. Truncation: rebuild every factor from data cut off at the signal date and
   confirm scores, universe and ranking match the full-history build exactly.
2. Scrambling: replace every price, volume and benchmark value *after* a cutoff
   with noise and confirm nothing decided on or before the cutoff changes --
   scores, the regime reading and the portfolio the backtest actually holds.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from momentum import backtest as bt
from momentum.config import DATA, PORTFOLIO, RULES
from momentum.screen import Factors
from momentum.universe import market_cap_panel

SPEC = replace(PORTFOLIO, n_hold=10, universe_top_n=40)
RULES_T = replace(RULES, min_turnover_cr=0.0, max_daily_move=1.0)


def _signal_dates(close, k=4):
    dates = bt.rebalance_dates(close.index, close.index[400], close.index[-30])
    return dates[:: max(len(dates) // k, 1)][:k]


def _scramble_after(df, cutoff, seed=0):
    out = df.copy()
    rng = np.random.default_rng(seed)
    mask = out.index > cutoff
    out.loc[mask] = out.loc[mask] * rng.uniform(0.3, 3.0, size=out.loc[mask].shape)
    return out


def test_ranking_identical_on_truncated_data(market):
    close, volume, shares, _ = market
    full_f = Factors(close, volume, RULES_T)
    full_m = market_cap_panel(close, shares)
    for d in _signal_dates(close):
        tf = Factors(close.loc[:d], volume.loc[:d], RULES_T)
        tm = market_cap_panel(close.loc[:d], shares.loc[:d])
        u_full = bt.universe_on(full_f, full_m, d, SPEC.universe_top_n)
        u_trunc = bt.universe_on(tf, tm, d, SPEC.universe_top_n)
        assert list(u_full) == list(u_trunc)
        a = full_f.rank_on(d, universe=u_full)
        b = tf.rank_on(d, universe=u_trunc)
        assert len(a) > SPEC.n_hold
        pd.testing.assert_frame_equal(a, b)


def test_factors_unchanged_when_future_is_scrambled(market):
    close, volume, _, _ = market
    cutoff = close.index[700]
    f1 = Factors(close, volume, RULES_T)
    f2 = Factors(_scramble_after(close, cutoff), _scramble_after(volume, cutoff, 1), RULES_T)
    for panel in ("vol", "sma", "max_move", "turnover_cr", "adv_cr", "ret_12_1"):
        pd.testing.assert_frame_equal(getattr(f1, panel).loc[:cutoff],
                                      getattr(f2, panel).loc[:cutoff])
    for L in RULES_T.lookbacks:
        pd.testing.assert_frame_equal(f1.components[L].loc[:cutoff],
                                      f2.components[L].loc[:cutoff])


def test_regime_uses_only_past_benchmark(market):
    _, _, _, bench = market
    cutoff = bench.index[600]
    r1 = bt.market_regime(bench)
    r2 = bt.market_regime(_scramble_after(bench.to_frame(), cutoff).iloc[:, 0].rename(bench.name))
    pd.testing.assert_series_equal(r1.loc[:cutoff], r2.loc[:cutoff])
    assert bt.risk_on(r1, cutoff) == bt.risk_on(r2, cutoff)


def test_backtest_holdings_unchanged_when_future_is_scrambled(market):
    close, volume, shares, bench = market
    cutoff = close.index[800]
    start, end = close.index[350], close.index[-1]

    def holdings(c, v, b):
        f = Factors(c, v, RULES_T)
        res = bt.run(f, market_cap_panel(c, shares), start, end, spec=SPEC, bench=b)
        h = res["holdings"]
        return h[h["date"] <= cutoff][["date", "rank", "score"]], res["trades"]

    h1, t1 = holdings(close, volume, bench)
    h2, t2 = holdings(_scramble_after(close, cutoff), _scramble_after(volume, cutoff, 1),
                      _scramble_after(bench.to_frame(), cutoff, 2).iloc[:, 0])
    assert len(h1) > 0
    pd.testing.assert_frame_equal(h1, h2)
    # Every decision taken on or before the cutoff -- including going to cash.
    before = t1["date"] <= cutoff
    pd.testing.assert_series_equal(t1.loc[before, "invested"], t2.loc[before, "invested"])
    pd.testing.assert_series_equal(t1.loc[before, "n"], t2.loc[before, "n"])


@pytest.mark.skipif(not (DATA / "close.pkl").exists(), reason="no cached NSE data")
def test_no_lookahead_on_real_data():
    close = pd.read_pickle(DATA / "close.pkl")
    volume = pd.read_pickle(DATA / "volume.pkl")
    shares = pd.read_pickle(DATA / "shares.pkl")
    full_f = Factors(close, volume)
    full_m = market_cap_panel(close, shares)
    for ds in ["2012-06-29", "2016-03-31", "2019-03-29", "2023-11-30"]:
        d = close.index[close.index <= ds][-1]
        tf = Factors(close.loc[:d], volume.loc[:d])
        tm = market_cap_panel(close.loc[:d], shares.loc[:d])
        n = PORTFOLIO.n_hold
        full = list(full_f.rank_on(d, bt.universe_on(full_f, full_m, d, PORTFOLIO.universe_top_n), n).index)
        trunc = list(tf.rank_on(d, bt.universe_on(tf, tm, d, PORTFOLIO.universe_top_n), n).index)
        assert full == trunc, f"look-ahead at {d.date()}"
