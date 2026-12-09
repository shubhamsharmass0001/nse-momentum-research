"""Performance statistics for an equity curve."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import TRADING_DAYS

RF = 0.06   # Indian risk-free ~6%; used only for Sharpe/Sortino


def _years(curve: pd.Series) -> float:
    return max((curve.index[-1] - curve.index[0]).days / 365.25, 1e-9)


def cagr(curve: pd.Series) -> float:
    return float(curve.iloc[-1] / curve.iloc[0]) ** (1 / _years(curve)) - 1.0


def drawdown(curve: pd.Series) -> pd.Series:
    return curve / curve.cummax() - 1.0


def max_drawdown(curve: pd.Series) -> float:
    return float(drawdown(curve).min())


def beta_alpha(curve: pd.Series, bench: pd.Series, rf: float = RF) -> tuple[float, float]:
    """CAPM beta and annualised Jensen's alpha against ``bench``.

    Regress daily strategy excess returns on daily benchmark excess returns
    (both over a daily risk-free rate). Alpha is the intercept, annualised.
    """
    s = curve.pct_change()
    b = bench.reindex(curve.index).ffill().pct_change()
    df = pd.concat([s, b], axis=1, keys=["s", "b"]).dropna()
    if len(df) < 20 or df["b"].var() == 0:
        return np.nan, np.nan
    rf_d = (1.0 + rf) ** (1.0 / TRADING_DAYS) - 1.0
    xs, xb = df["s"] - rf_d, df["b"] - rf_d
    beta = float(np.cov(xs, xb, ddof=1)[0, 1] / xb.var(ddof=1))
    alpha_d = float(xs.mean() - beta * xb.mean())
    return beta, (1.0 + alpha_d) ** TRADING_DAYS - 1.0


def summarise(curve: pd.Series, label: str = "", bench: pd.Series | None = None) -> dict:
    """Headline stats from a daily equity curve (beta/alpha if ``bench`` given)."""
    rets = curve.pct_change().dropna()
    ann_vol = float(rets.std() * np.sqrt(TRADING_DAYS))
    c = cagr(curve)
    downside = rets[rets < 0]
    dvol = float(downside.std() * np.sqrt(TRADING_DAYS)) if len(downside) else np.nan
    mdd = max_drawdown(curve)
    dd = drawdown(curve)

    # Longest stretch below a previous peak, in calendar days.
    under = dd < -1e-9
    longest, run_start = 0, None
    for ts, u in under.items():
        if u and run_start is None:
            run_start = ts
        elif not u and run_start is not None:
            longest = max(longest, (ts - run_start).days); run_start = None
    if run_start is not None:
        longest = max(longest, (under.index[-1] - run_start).days)

    monthly = curve.resample("ME").last().pct_change().dropna()
    beta, alpha = beta_alpha(curve, bench) if bench is not None else (np.nan, np.nan)
    return {
        "label": label,
        "start": str(curve.index[0].date()),
        "end": str(curve.index[-1].date()),
        "years": round(_years(curve), 2),
        "total_return": float(curve.iloc[-1] / curve.iloc[0] - 1.0),
        "cagr": c,
        "ann_vol": ann_vol,
        "max_drawdown": mdd,
        "mar": c / abs(mdd) if mdd else np.nan,
        "sharpe": (c - RF) / ann_vol if ann_vol else np.nan,
        "sortino": (c - RF) / dvol if dvol and not np.isnan(dvol) else np.nan,
        "beta": beta,
        "alpha": alpha,
        "longest_dd_days": longest,
        "monthly_win_rate": float((monthly > 0).mean()) if len(monthly) else np.nan,
        "best_month": float(monthly.max()) if len(monthly) else np.nan,
        "worst_month": float(monthly.min()) if len(monthly) else np.nan,
    }


def yearly_returns(curve: pd.Series) -> pd.Series:
    """Calendar-year returns, with the first and last years partial."""
    yr = curve.resample("YE").last()
    first = pd.Series([curve.iloc[0]], index=[curve.index[0]])
    return pd.concat([first, yr]).pct_change().dropna()


def monthly_table(curve: pd.Series) -> pd.DataFrame:
    m = curve.resample("ME").last().pct_change().dropna()
    df = m.to_frame("ret")
    df["year"], df["month"] = df.index.year, df.index.month
    return df.pivot_table(index="year", columns="month", values="ret")


def rolling_cagr(curve: pd.Series, window_years: int = 3) -> pd.Series:
    w = int(window_years * TRADING_DAYS)
    if len(curve) <= w:
        return pd.Series(dtype=float)
    return (curve / curve.shift(w)) ** (1 / window_years) - 1.0


def rebase(curve: pd.Series, start=None, end=None) -> pd.Series:
    """Slice ``curve`` to [start, end) and rebase it to 1.0."""
    seg = curve
    if start is not None:
        seg = seg.loc[pd.Timestamp(start):]
    if end is not None:
        seg = seg.loc[:pd.Timestamp(end) - pd.Timedelta(days=1)]
    return seg / seg.iloc[0]


def percentile_vs(value: float, sample: list[float]) -> float:
    """Where ``value`` sits inside ``sample``, 0-100."""
    arr = np.asarray(sample, dtype=float)
    arr = arr[~np.isnan(arr)]
    return float((arr < value).mean() * 100) if len(arr) else np.nan
