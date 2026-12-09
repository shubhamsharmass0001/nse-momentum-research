"""Synthetic market fixtures, so the test suite runs offline in seconds."""
from __future__ import annotations

import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd
import pytest


def make_market(n_stocks: int = 60, n_days: int = 1100, seed: int = 7):
    """Random-walk prices with persistent per-stock drift, so momentum exists."""
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2012-01-02", periods=n_days)
    drift = rng.normal(0.0004, 0.0008, n_stocks)
    vol = rng.uniform(0.012, 0.025, n_stocks)
    rets = rng.normal(drift, vol, size=(n_days, n_stocks))
    # Slow regime switch in drift halfway through, so rankings change over time.
    rets[n_days // 2:] += rng.normal(0, 0.0006, n_stocks)
    rets = np.clip(rets, -0.12, 0.12)
    cols = [f"S{i:02d}.NS" for i in range(n_stocks)]
    close = pd.DataFrame(100 * np.exp(np.cumsum(rets, axis=0)), index=idx, columns=cols)
    volume = pd.DataFrame(rng.uniform(2e6, 6e6, size=close.shape), index=idx, columns=cols)
    shares = pd.DataFrame(rng.uniform(1e7, 1e8, size=(1, n_stocks)),
                          index=idx[:1], columns=cols)
    bench = close.mean(axis=1)
    return close, volume, shares, bench


@pytest.fixture(scope="session")
def market():
    return make_market()
