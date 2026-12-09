# Systematic momentum strategy on Indian equities (NSE)

A research and backtesting framework for a **risk-adjusted momentum strategy on NIFTY 500
stocks, 2011–2026**: rank, filter, backtest, test against luck, report.

Written report → [REPORT.md](REPORT.md) · Interactive page → `docs/index.html`

Built with Python, pandas, NumPy, Matplotlib, yfinance and pytest.

---

## The strategy

Rank stocks by how much they have run *per unit of risk taken*, not by raw return, so the
ranking isn't dominated by a handful of violently volatile names.

```
SCORE     for L = 6 months and 12 months:
              ratio_L = (return from t-L to t-1 month) / (annualised sigma of daily returns, 252d)
          z-score each ratio across the eligible universe, then average the two

FILTERS   a stock must pass all of these to be ranked
  1. Close > 200-day SMA                          trade only established uptrends
  2. No single-day move > 15% in the lookback     drop news-spike momentum
  3. 20-day average traded value > Rs 5 crore     liquidity: must be exitable
  4. Close > Rs 10 and >= 300 bars of history     sanity
  5. Inside the point-in-time top 500 by mcap     the reconstructed NIFTY 500

REGIME    hold stocks only while the NIFTY 500 is above its own 200-day SMA;
          otherwise move the whole book to cash for the month

PORTFOLIO rank descending, hold the top 25, equal weight, rebalance monthly
          rank buffer: keep a stock already held while it still ranks inside the top 40
          costs 30 bps per side on traded value
```

Every number lives in [`momentum/config.py`](momentum/config.py), so the rules in the report and
the rules in the backtest cannot drift apart.

## Realistic mechanics

- **Weight drift.** Between rebalances the book is marked to market daily and the weights drift
  with prices. Each rebalance trades from the drifted weights, so turnover is measured honestly.
- **Costs: 30 bps per side** on the sum of absolute weight changes (buys plus sells):

  | Component | bps per side |
  |---|---:|
  | STT (0.1% on delivery buys and sells) | 10.0 |
  | Stamp duty (0.015% on buys) | 1.5 |
  | Exchange, SEBI fees, GST | 0.5 |
  | Slippage and impact allowance | 18.0 |
  | **Total** | **30.0** |

- **Rank buffer.** Swapping a stock ranked 26th for one ranked 25th costs money and adds nothing.
  A held stock stays until it drops out of the top 40, which cuts turnover.
- **Reported metrics:** CAGR, volatility, Sharpe, Sortino, max drawdown, MAR, beta and
  annualised (Jensen's) alpha against the NIFTY 500, calendar-year and monthly returns.

## Skill vs luck

Beating the NIFTY 500 alone doesn't show skill: the gap could come from size tilts or equal
weighting rather than from the ranking. So the strategy is scored against
**200 Monte Carlo random portfolios**: 25 stocks drawn at random from the same eligible universe
on the same dates, with the same regime filter, costs and rebalancing. Only the stock choice is
random.

Because the random portfolios come from the same universe, any survivorship bias left in it
lifts them exactly as much as the strategy. The percentile measures the ranking, not the data.

On top of that:

- **20-setting parameter grid.** 5 portfolio sizes (15, 20, 25, 30, 40) × 4 score definitions
  (6m/vol, 12m/vol, 6m+12m/vol, 6m+12m raw). Each setting is scored in-sample and out-of-sample.
- **Out-of-sample split.** 2011–2018 is in-sample, 2019–2026 is out-of-sample. Each half is also
  scored against its own random portfolios.
- **Robustness runs.** Costs at 50 and 100 bps, no rank buffer, no regime filter, quarterly
  rebalancing, a top-200 and a top-750 universe.

## Why the universe is rebuilt rather than downloaded

Backtesting over *today's* NIFTY 500 quietly deletes every company that fell out of the index
along the way, which is exactly the set that did badly. So membership is reconstructed:

- **Pool**: NIFTY 500 ∪ Total Market 750 ∪ Microcap 250 ∪ the full NSE equity list (~2,300
  symbols). A company that has since collapsed out of the indices is still in the pool.
- **Membership at date *t***: rank the pool by market cap from *that date's* adjusted price ×
  *that date's* shares outstanding (`yfinance.Ticker.get_shares_full`), and take the top 500.
  Where Yahoo has no share count yet (common before ~2014), the remaining slots are filled by
  one-year average traded value on that date.

## No look-ahead bias

`pytest` runs offline in a few seconds on synthetic data, plus on the real cached data when it
is present:

- **Truncation test.** Rebuild every factor from data cut off at the signal date. Scores,
  universe and ranking must match the full-history build exactly.
- **Scramble test.** Replace every price, volume and benchmark value after a cutoff with noise.
  No factor value, regime reading or portfolio decision on or before the cutoff may change.
- **Mechanics tests.** Rank buffer, cost = turnover × bps, weight drift, regime-to-cash,
  reproducible random portfolios, beta/alpha recovery.

## Layout

```
momentum/
  config.py      every tunable number, in one place
  data.py        NSE constituent files, adjusted prices, point-in-time share counts (cached)
  universe.py    market-cap reconstruction of index membership
  screen.py      the score and the filters
  backtest.py    regime filter, rank buffer, drift, costs, and the random null
  metrics.py     CAGR, drawdown, Sharpe, Sortino, beta/alpha, rolling and percentile stats
  charts.py      the 5 report charts (Matplotlib)
scripts/
  fetch_data.py    download and cache everything (first run is slow, then incremental)
  run_backtest.py  the full study -> data/results.json
  make_report.py   -> REPORT.md + docs/charts/*.png
  build_site.py    -> docs/index.html
  screen.py        today's ranking, on the command line
tests/           pytest suite (no look-ahead, mechanics, metrics)
```

## Running it

```bash
pip install -r requirements.txt

pytest                             # tests, offline
python scripts/fetch_data.py       # caches to data/ ; safe to re-run, incremental
python scripts/run_backtest.py     # the study (2011 -> today)
python scripts/make_report.py      # REPORT.md with 5 charts
python scripts/build_site.py       # docs/index.html

python scripts/screen.py -n 25     # today's top 25
```

Data comes from NSE's public constituent files and Yahoo Finance. No API key needed.

## Caveats

- **The pool has a floor.** A company delisted outright is in no current NSE file and cannot
  enter the pool at any date. Most survivorship bias is removed; not all of it.
- **Early-year data is thinner.** Yahoo's share-count history before ~2014 is patchy, so the
  early universe leans on the traded-value fallback.
- **Cash earns nothing** in the model when the regime filter is off, which understates returns
  slightly.
- **Backtests are not returns.** No live execution, no market impact from trading real size in
  mid caps, no taxes.

---

*Research and education only. Backtested results are hypothetical, contain no live execution,
and are not a recommendation to buy or sell any security.*
