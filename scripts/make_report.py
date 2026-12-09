"""Render data/results.json as REPORT.md — the detailed written report."""
from __future__ import annotations
import json, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from momentum.config import DATA, ROOT, DOCS
from momentum.charts import render_all

D = json.loads((DATA / "results.json").read_text())
S, B, N, C = D["summary"], D["benchmark"], D["null"], D["config"]
R, P = C["rules"], C["portfolio"]

def pc(x, d=1): return "—" if x is None else f"{x*100:.{d}f}%"
def nu(x, d=2): return "—" if x is None else f"{x:.{d}f}"

def row(s, extra=""):
    return (f"| {s['label']} | {pc(s['cagr'])} | {pc(s['total_return'],0)} | {pc(s['max_drawdown'])} "
            f"| {pc(s['ann_vol'])} | {nu(s['sharpe'])} | {nu(s.get('sortino'))} "
            f"| {nu(s.get('beta'))} | {pc(s.get('alpha'))} |{extra}")

HDR = ("| | CAGR | Total | Max DD | Vol | Sharpe | Sortino | Beta | Alpha |\n"
       "|---|---:|---:|---:|---:|---:|---:|---:|---:|")

CHART_DIR = DOCS / "charts"
render_all(D, CHART_DIR)
def chart(name, alt):
    return f"![{alt}](docs/charts/{name})\n"

verdict_ok = N["cagr_percentile"] >= 80 and all(s["null_pctile"] >= 70 for s in D["splits"])

L = []
A = L.append
A(f"# NSE Momentum — risk-adjusted momentum screener and backtest\n")
A(f"*Generated {D['generated']}. Data cut {D['data_coverage']['price_last']}. "
  "Interactive version: `docs/index.html`.*\n")

A("## The rules\n")
A("```")
LB = " and ".join(f"{d // 21}m" for d in R["lookbacks"])
A(f"SCORE   = average z-score of  (return from t-L to t-{R['skip_days']}d) / (annualised sigma, {R['vol_days']}d)")
A(f"          for L = {LB}: risk-adjusted momentum, skipping the latest month\n")
A("FILTERS   a name must pass all of these to be ranked")
A(f"  1. Close > {R['sma_days']}-day SMA                            trade only established uptrends")
A(f"  2. No single-day move > {pc(R['max_daily_move'],0)} in the lookback       drop news-spike momentum")
A(f"  3. {R['turnover_days']}-day average traded value > Rs {R['min_turnover_cr']} crore    must be exitable")
A(f"  4. Close > Rs {R['min_price']} and >= {R['min_history_days']} bars of history      sanity")
A(f"  5. Inside the point-in-time top {P['universe_top_n']} by market cap   the reconstructed NIFTY 500\n")
A(f"REGIME  Hold stocks only while the NIFTY 500 is above its {P['regime_sma_days']}-day SMA; else cash\n")
A(f"PORTFOLIO Rank descending, hold the top {P['n_hold']}, {P['weighting']} weight")
A(f"          Keep a held stock while it ranks inside the top {P['buffer_rank']} (rank buffer)")
A(f"          Rebalance {'monthly' if P['rebalance']=='ME' else P['rebalance']}, costs {P['cost_bps']:g} bps per side on traded value")
A("```\n")

A("## Headline result\n")
A(f"{S['start']} to {S['end']} ({S['years']} years), net of costs.\n")
A(HDR)
A(row(S)); A(row(B))
A("")
A(chart("equity_curve.png", "Growth of Rs 1"))
A(chart("drawdown.png", "Drawdown"))
A(f"- **Rs 1 grew to Rs {1+S['total_return']:.2f}** against Rs {1+B['total_return']:.2f} for the index.")
A(f"- Worst peak-to-trough loss **{pc(S['max_drawdown'])}**, and the longest time spent below a "
  f"previous high was **{S['longest_dd_days']} days** (~{S['longest_dd_days']/365:.1f} years).")
A(f"- {pc(S['monthly_win_rate'],0)} of months positive; best {pc(S['best_month'])}, worst {pc(S['worst_month'])}.")
A(f"- Beta to the NIFTY 500 **{nu(S['beta'])}**, annualised alpha **{pc(S['alpha'])}** "
  f"(daily CAPM regression over a {6}% risk-free rate).")
A(f"- The regime filter kept the book in cash for {D['turnover'].get('months_in_cash', 0)} of "
  f"{D['turnover']['n_rebalances']} months.\n")

A("## The honest benchmark: is this better than luck?\n")
A("Beating the cap-weighted NIFTY 500 can come from size or equal-weighting rather than from the "
  "ranking. The test that matters is where the ruleset lands inside the distribution of random portfolios drawn from the same "
  "eligible names on the same dates.\n")
A("**What this null does and does not test.** The random portfolios are drawn from names that "
  "already passed every filter — above the 200-day average, liquid enough, no spike — and only "
  "the *ranking* is randomised. So the percentile below measures what the momentum score adds "
  "*on top of* the filters, which is the strict reading. It gives the score no credit for the "
  "filters' own contribution. The `6m+12m raw` rows in the parameter grid are "
  "what isolates the volatility divisor specifically. The random portfolios also follow the "
  "same market-regime filter, so they are in cash in the same months.\n")
A("**Why this also controls for survivorship bias.** The random portfolios are drawn from the "
  "same reconstructed universe on the same dates. Whatever survivorship bias is left in that "
  "universe lifts them exactly as much as it lifts the strategy, so the percentile measures the "
  "ranking, not the data.\n")
A(f"- {N['n']} random 25-stock portfolios: median CAGR **{pc(N['median_cagr'])}**, "
  f"5th–95th percentile {pc(N['p05_cagr'])} to {pc(N['p95_cagr'])}.")
A(f"- The ruleset's {pc(S['cagr'])} sits at the **{N['cagr_percentile']:.0f}th percentile** of that distribution.")
if B["cagr"] < N["median_cagr"]:
    A(f"- For reference the NIFTY 500 itself returned {pc(B['cagr'])} — below the random median, "
      "so beating the index alone would prove little.\n")
else:
    A(f"- For reference the NIFTY 500 returned {pc(B['cagr'])}, above the random median: the random "
      "portfolios share the strategy's months in cash and have no ranking edge, so the index is "
      "the easier bar here and the random distribution is the stricter one.\n")
A(chart("null_hist.png", "Random-portfolio distribution"))

A("### Out-of-sample split\n")
A(f"Everything before {C['backtest']['oos_start']} is in-sample; everything after is "
  "out-of-sample. Each window is scored against its own set of random portfolios.\n")
A("| Window | CAGR | Sharpe | Max DD | NIFTY 500 | Random median | Percentile |\n"
  "|---|---:|---:|---:|---:|---:|---:|")
for s in D["splits"]:
    A(f"| {s['label']} ({s['start']} → {s['end']}) | {pc(s['cagr'])} | {nu(s['sharpe'])} "
      f"| {pc(s['max_drawdown'])} | {pc(s.get('bench_cagr'))} "
      f"| {pc(s['null_median_cagr'])} | **{s['null_pctile']:.0f}th** |")
A("")

G, GS = D.get("grid") or [], D.get("grid_stats") or {}
if G:
    A("## Parameter grid\n")
    A(f"{GS['n_settings']} settings: 5 portfolio sizes × 4 score definitions. Each is run over "
      "the full window and scored separately in-sample and out-of-sample. A result that only "
      "works at one setting is a curve fit.\n")
    A(chart("param_grid.png", "Parameter grid"))
    A("| Score | Stocks | CAGR | Sharpe | Max DD | IS Sharpe | OOS Sharpe | Turnover/mo |\n"
      "|---|---:|---:|---:|---:|---:|---:|---:|")
    for g in G:
        lbl = f"**{g['score']}**" if g["base"] else g["score"]
        A(f"| {lbl} | {g['n_hold']} | {pc(g['cagr'])} | {nu(g['sharpe'])} | {pc(g['max_drawdown'])} "
          f"| {nu(g['is_sharpe'])} | {nu(g['oos_sharpe'])} | {pc(g['avg_turnover']/2, 0)} |")
    A("")
    A(f"- {GS['n_beat_null_median']} of {GS['n_settings']} settings beat the median random portfolio.")
    A(f"- Rank correlation between in-sample and out-of-sample Sharpe: "
      f"**{nu(GS['is_oos_sharpe_rank_corr'])}**.")
    A(f"- The best in-sample setting ({GS['best_is']['score']}, {GS['best_is']['n_hold']} stocks) "
      f"ranked #{GS['best_is_oos_rank']} of {GS['n_settings']} out-of-sample.\n")

A("## Robustness\n")
A("Same rules, one knob moved at a time.\n")
A(HDR.replace("| |", "| Variant |"))
A(row({**S, "label": "Base case (as specified)"}))
for r in D["robustness"]:
    A(row(r))
A("")

A("## Year by year\n")
A(chart("yearly.png", "Calendar-year returns"))
A("| Year | Momentum 25 | NIFTY 500 |\n|---|---:|---:|")
for y, v in D["yearly"].items():
    A(f"| {y} | {pc(v)} | {pc(D['yearly_bench'].get(y))} |")
A("\n*First and last years are partial.*\n")

A("## Turnover and cost\n")
T = D["turnover"]
A(f"- {T['n_rebalances']} monthly rebalances, {T.get('months_in_cash', 0)} of them in cash.")
CB = C.get("cost_breakdown_bps", {})
if CB:
    A(f"- Cost per side: **{P['cost_bps']:g} bps** = " + ", ".join(
        f"{k.replace('_', ' ')} {v:g}" for k, v in CB.items()) + " (bps).")
nb = next((r for r in D["robustness"] if "No rank buffer" in r["label"]), None)
if nb and nb.get("avg_turnover") is not None:
    A(f"- The rank buffer cuts average monthly turnover from {pc(nb['avg_turnover']/2,0)} "
      f"to {pc(T['avg_monthly_turnover']/2,0)} of the book.")
A(f"- Average **{T['avg_names_replaced']:.1f} of {P['n_hold']} names replaced** each month "
  f"({pc(T['avg_monthly_turnover']/2,0)} of the book).")
A(f"- Total cost charged across the whole backtest: {pc(T['total_cost_drag'],1)} of compounded value.")
A(f"- At 100 bps/side the strategy still returns "
  f"{pc(next((r['cagr'] for r in D['robustness'] if '100 bps' in r['label']), None))}.\n")

A("## Current ranking\n")
A(f"Top {min(25,len(D['live_screen']))} as of {D['data_coverage']['price_last']}. "
  "Research output, not advice.\n")
if D.get("regime_risk_on") is False:
    A("**Regime filter is off: the NIFTY 500 is below its 200-day average, so the strategy "
      "would hold cash.** The ranking below is shown for reference.\n")
A("| # | Symbol | Company | Industry | Score | 6m−1m | 12m−1m | σ ann. | Rs Close |\n|---:|---|---|---|---:|---:|---:|---:|---:|")
for r in D["live_screen"][:25]:
    A(f"| {r['rank']} | **{r['symbol']}** | {r['name'][:34]} | {r['industry'][:26]} | "
      f"{nu(r['score'])} | {pc(r.get('ret_6_1'),0)} | {pc(r['ret_12_1'],0)} | {pc(r['vol'],0)} | {r['close']:.1f} |")
A("")

A("## Method\n")
cov = D["data_coverage"]
A("**The universe is rebuilt, not assumed.** Running this over *today's* NIFTY 500 would quietly "
  "delete every company that fell out of the index along the way — which is exactly the set that "
  "did badly — and inflate any long-only result. Instead:\n")
A(f"- The candidate pool is the union of NIFTY 500, Total Market 750, Microcap 250 **and the full "
  f"NSE equity list** — {cov['pool_symbols']} symbols, of which {cov['priced_symbols']} have usable "
  f"price history and {cov['mcap_symbols']} have point-in-time share counts.")
A("- Index membership is rebuilt at every rebalance by ranking that pool on market cap computed "
  "from *that date's* price and *that date's* shares outstanding (a real shares-outstanding time "
  "series, not today's count projected backwards). Where Yahoo has no share count yet (common "
  "before ~2014), the remaining slots are filled by one-year average traded value on that date.")
A(f"- Prices are split/bonus-adjusted daily closes, {cov['price_first']} to {cov['price_last']}.\n")

A("**Backtest assumptions.** Signals use data up to and including the rebalance close and the book "
  "is assumed established at that same close — one bar of optimism, which the "
  f"{P['cost_bps']} bps/side cost assumption is set generously to offset. Costs are charged on "
  "traded value at each rebalance, from the drifted weights, and cover STT, stamp duty, exchange "
  "fees and slippage. No leverage, no shorting, no stop losses; fully invested except when the "
  "regime filter moves the book to cash, which earns nothing in this model.\n")
A("**No look-ahead.** `pytest` runs tests that rebuild every signal from data truncated at the "
  "signal date, and that scramble all prices after a cutoff, and check that no score, universe "
  "member, regime reading or portfolio choice before the cutoff changes.\n")

A("## Caveats\n")
A("- **The pool still has a floor.** A company delisted outright is absent from every current NSE "
  "file and cannot enter the pool at any date. The reconstruction removes most survivorship bias, "
  "not all of it.")
A("- **Reconstructed membership is not official membership.** Market-cap ranking reproduces NSE's "
  "primary selection criterion but not its liquidity screens, cutoff buffers or review calendar, "
  "so names at the 500 boundary differ from the official list.")
A(f"- **One market.** {S['years']} years covers the 2011 and 2015–16 drawdowns, the COVID crash and "
  "recovery, a 2022 correction and a long mid-cap bull run — but no prolonged Indian bear market. Momentum's known failure mode is "
  "the sharp reversal that ends a downtrend, and this window is thin on those.")
A("- **Backtests are not returns.** No live execution, no impact from trading real size in mid "
  "caps, no taxes.\n")

A("## Reproducing\n")
A("```bash\npip install -r requirements.txt\npython scripts/fetch_data.py     # ~20 min, cached\n"
  "python scripts/run_backtest.py   # writes data/results.json\n"
  "python scripts/make_report.py    # writes REPORT.md + docs/charts/*.png\n"
  "pytest                           # unit tests, incl. no-look-ahead\n"
  "python scripts/build_site.py     # writes docs/index.html\n"
  "python scripts/screen.py -n 25   # today's ranking\n```\n")
A("*Research and education only. Backtested results are hypothetical, contain no live "
  "execution, and are not a recommendation to buy or sell any security.*")

(ROOT / "REPORT.md").write_text("\n".join(L))
TEXT_OUT = "\n".join(L)
print(f"[report] wrote REPORT.md ({len(TEXT_OUT)//1024} KB) and {len(list(CHART_DIR.glob('*.png')))} charts, "
      f"verdict_ok={verdict_ok}")
