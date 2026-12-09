"""The five report charts, rendered with Matplotlib from data/results.json.

    1. equity_curve.png   strategy vs NIFTY 500 vs the random-portfolio band (log)
    2. drawdown.png       underwater curve, strategy vs NIFTY 500
    3. null_hist.png      Monte Carlo distribution of random-portfolio CAGRs
    4. yearly.png         calendar-year returns, strategy vs NIFTY 500
    5. param_grid.png     out-of-sample Sharpe across the 20-setting grid
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

STRAT = "#257de0"      # categorical slot 1 (blue)
BENCH = "#f47230"      # categorical slot 2 (orange)
NULL = "#9c9c9c"       # neutral: the random-portfolio null
TEXT = "#191919"
TEXT2 = "#666666"
GRID = "#e6e6e6"


def _style():
    plt.rcParams.update({
        "figure.dpi": 130, "savefig.dpi": 130, "font.size": 9,
        "axes.edgecolor": GRID, "axes.labelcolor": TEXT2, "axes.titlecolor": TEXT,
        "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
        "axes.spines.top": False, "axes.spines.right": False,
        "xtick.color": TEXT2, "ytick.color": TEXT2, "legend.frameon": False,
        "lines.linewidth": 2.0,
    })


def _series(points) -> pd.Series:
    if not points:
        return pd.Series(dtype=float)
    return pd.Series([p["v"] for p in points],
                     index=pd.to_datetime([p["d"] for p in points]))


def _pct(ax, axis="y", decimals=0):
    fmt = matplotlib.ticker.PercentFormatter(1.0, decimals=decimals)
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fmt)


def equity_curve(D, out: Path):
    C = D["curves"]
    s, b = _series(C["strategy"]), _series(C["benchmark"])
    fig, ax = plt.subplots(figsize=(8, 4))
    band = C.get("null_band")
    if band:
        lo, mid, hi = (_series(band[k]) for k in ("p05", "p50", "p95"))
        ax.fill_between(lo.index, lo.values, hi.reindex(lo.index).values,
                        color=NULL, alpha=0.25, linewidth=0,
                        label="Random portfolios, 5th–95th pct")
        ax.plot(mid.index, mid.values, color=NULL, linewidth=1.2, label="Random median")
    ax.plot(b.index, b.values, color=BENCH, label="NIFTY 500")
    ax.plot(s.index, s.values, color=STRAT, label="Momentum 25")
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}x"))
    ax.set_title("Growth of Rs 1 (log scale, net of costs)")
    ax.legend(loc="upper left")
    for ser, col in ((s, STRAT), (b, BENCH)):
        ax.annotate(f"{ser.iloc[-1]:.1f}x", (ser.index[-1], ser.iloc[-1]),
                    xytext=(4, 0), textcoords="offset points", color=TEXT,
                    va="center", fontsize=8)
    fig.tight_layout(); fig.savefig(out); plt.close(fig)


def drawdown(D, out: Path):
    C = D["curves"]
    s, b = _series(C["drawdown"]), _series(C["bench_drawdown"])
    fig, ax = plt.subplots(figsize=(8, 3))
    ax.plot(b.index, b.values, color=BENCH, linewidth=1.4, label="NIFTY 500")
    ax.fill_between(s.index, s.values, 0, color=STRAT, alpha=0.15, linewidth=0)
    ax.plot(s.index, s.values, color=STRAT, label="Momentum 25")
    _pct(ax)
    ax.set_title("Drawdown from previous peak")
    ax.legend(loc="lower left")
    fig.tight_layout(); fig.savefig(out); plt.close(fig)


def null_hist(D, out: Path):
    N, S = D["null"], D["summary"]
    fig, ax = plt.subplots(figsize=(8, 3.2))
    ax.hist(N["cagrs"], bins=30, color=NULL, edgecolor="white", linewidth=1)
    ax.axvline(S["cagr"], color=STRAT, linewidth=2)
    ax.axvline(D["benchmark"]["cagr"], color=BENCH, linewidth=2)
    top = ax.get_ylim()[1]
    ax.text(S["cagr"], top * 0.95, f" Momentum 25: {S['cagr']:.1%}\n "
            f"({N['cagr_percentile']:.0f}th pct)", color=TEXT, va="top", fontsize=8)
    ax.text(D["benchmark"]["cagr"], top * 0.6, f" NIFTY 500: {D['benchmark']['cagr']:.1%}",
            color=TEXT, va="top", fontsize=8)
    _pct(ax, "x")
    ax.set_xlabel("CAGR")
    ax.set_ylabel("Random portfolios")
    ax.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
    ax.set_title(f"Skill vs luck: {N['n']} Monte Carlo random portfolios")
    ax.grid(axis="x", visible=False)
    fig.tight_layout(); fig.savefig(out); plt.close(fig)


def yearly(D, out: Path):
    ys = list(D["yearly"].keys())
    sv = [D["yearly"][y] for y in ys]
    bv = [D["yearly_bench"].get(y, np.nan) for y in ys]
    x = np.arange(len(ys)); w = 0.38
    fig, ax = plt.subplots(figsize=(8, 3.4))
    ax.bar(x - w / 2 - 0.01, sv, w, color=STRAT, label="Momentum 25")
    ax.bar(x + w / 2 + 0.01, bv, w, color=BENCH, label="NIFTY 500")
    ax.axhline(0, color=TEXT2, linewidth=0.8)
    ax.set_xticks(x, ys)
    _pct(ax)
    ax.grid(axis="x", visible=False)
    ax.set_title("Calendar-year returns (first and last years partial)")
    ax.legend(loc="upper left", ncols=2)
    fig.tight_layout(); fig.savefig(out); plt.close(fig)


def param_grid(D, out: Path):
    g = pd.DataFrame(D.get("grid") or [])
    fig, ax = plt.subplots(figsize=(8, 3.2))
    if g.empty:
        ax.text(0.5, 0.5, "Grid not run (--quick)", ha="center", va="center")
        ax.axis("off")
    else:
        piv = g.pivot(index="score", columns="n_hold", values="oos_sharpe")
        piv = piv.reindex([s for s in ("6m / vol", "12m / vol", "6m+12m / vol",
                                       "6m+12m raw") if s in piv.index])
        im = ax.imshow(piv.values, cmap="Blues", aspect="auto")
        ax.set_xticks(range(piv.shape[1]), [str(c) for c in piv.columns])
        ax.set_yticks(range(piv.shape[0]), piv.index)
        ax.set_xlabel("Stocks held")
        ax.grid(False)
        vmin, vmax = np.nanmin(piv.values), np.nanmax(piv.values)
        span = (vmax - vmin) or 1.0
        for i in range(piv.shape[0]):
            for j in range(piv.shape[1]):
                v = piv.values[i, j]
                base = bool(g[(g["score"] == piv.index[i]) &
                              (g["n_hold"] == piv.columns[j])]["base"].any())
                ax.text(j, i, f"{v:.2f}" + (" *" if base else ""), ha="center",
                        va="center", fontsize=8,
                        color="white" if (v - vmin) / span > 0.55 else TEXT)
        fig.colorbar(im, ax=ax, shrink=0.8, label="Out-of-sample Sharpe")
        ax.set_title("Parameter grid: out-of-sample Sharpe (* = base case)")
    fig.tight_layout(); fig.savefig(out); plt.close(fig)


CHARTS = [
    ("equity_curve.png", equity_curve),
    ("drawdown.png", drawdown),
    ("null_hist.png", null_hist),
    ("yearly.png", yearly),
    ("param_grid.png", param_grid),
]


def render_all(D: dict, out_dir: Path) -> list[Path]:
    _style()
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, fn in CHARTS:
        p = out_dir / name
        fn(D, p)
        paths.append(p)
    return paths
