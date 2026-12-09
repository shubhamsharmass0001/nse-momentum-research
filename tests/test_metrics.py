from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from momentum import metrics


def _curve(rets, start="2015-01-01"):
    idx = pd.bdate_range(start, periods=len(rets) + 1)
    return pd.Series(np.concatenate([[1.0], np.cumprod(1 + np.asarray(rets))]), index=idx)


def test_cagr_and_drawdown():
    idx = pd.to_datetime(["2020-01-01", "2021-01-01", "2022-01-01"])
    c = pd.Series([1.0, 0.5, 4.0], index=idx)
    assert metrics.cagr(c) == pytest.approx(1.0, rel=1e-2)        # 4x in 2 years
    assert metrics.max_drawdown(c) == pytest.approx(-0.5)


def test_beta_alpha_recovered():
    rng = np.random.default_rng(0)
    b = rng.normal(0.0004, 0.01, 2000)
    s = 1.5 * b + 0.0002 + rng.normal(0, 0.001, 2000)
    beta, alpha = metrics.beta_alpha(_curve(s), _curve(b))
    assert beta == pytest.approx(1.5, abs=0.02)
    assert alpha > 0
    beta_self, alpha_self = metrics.beta_alpha(_curve(b), _curve(b))
    assert beta_self == pytest.approx(1.0) and alpha_self == pytest.approx(0.0, abs=1e-9)


def test_summarise_reports_every_headline_stat():
    rng = np.random.default_rng(1)
    b = _curve(rng.normal(0.0004, 0.01, 800))
    s = _curve(rng.normal(0.0006, 0.012, 800))
    st = metrics.summarise(s, "x", bench=b)
    for k in ("cagr", "sharpe", "sortino", "max_drawdown", "beta", "alpha"):
        assert np.isfinite(st[k]), k


def test_rebase_and_percentile():
    c = _curve([0.01] * 50)
    r = metrics.rebase(c, c.index[10], c.index[20])
    assert r.iloc[0] == 1.0 and r.index[-1] < c.index[20]
    assert metrics.percentile_vs(5, [1, 2, 3, 4, 6]) == 80.0
