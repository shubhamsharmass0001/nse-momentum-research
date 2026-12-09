# NSE Momentum — risk-adjusted momentum screener and backtest

*Generated 2026-12-09. Data cut 2026-12-09. Interactive version: `docs/index.html`.*

## The rules

```
SCORE   = average z-score of  (return from t-L to t-21d) / (annualised sigma, 252d)
          for L = 6m and 12m: risk-adjusted momentum, skipping the latest month

FILTERS   a name must pass all of these to be ranked
  1. Close > 200-day SMA                            trade only established uptrends
  2. No single-day move > 15% in the lookback       drop news-spike momentum
  3. 20-day average traded value > Rs 5.0 crore    must be exitable
  4. Close > Rs 10.0 and >= 300 bars of history      sanity
  5. Inside the point-in-time top 500 by market cap   the reconstructed NIFTY 500

REGIME  Hold stocks only while the NIFTY 500 is above its 200-day SMA; else cash

PORTFOLIO Rank descending, hold the top 25, equal weight
          Keep a held stock while it ranks inside the top 40 (rank buffer)
          Rebalance monthly, costs 30 bps per side on traded value
```

## Headline result

2011-01-31 to 2026-12-09 (15.85 years), net of costs.

| | CAGR | Total | Max DD | Vol | Sharpe | Sortino | Beta | Alpha |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Momentum 25 | 14.9% | 799% | -31.1% | 15.2% | 0.58 | 0.57 | 0.53 | 6.3% |
| NIFTY 500 | 11.3% | 448% | -38.3% | 16.2% | 0.33 | 0.41 | 1.00 | 0.0% |

![Growth of Rs 1](docs/charts/equity_curve.png)

![Drawdown](docs/charts/drawdown.png)

- **Rs 1 grew to Rs 8.99** against Rs 5.48 for the index.
- Worst peak-to-trough loss **-31.1%**, and the longest time spent below a previous high was **1122 days** (~3.1 years).
- 46% of months positive; best 12.4%, worst -12.6%.
- Beta to the NIFTY 500 **0.53**, annualised alpha **6.3%** (daily CAPM regression over a 6% risk-free rate).
- The regime filter kept the book in cash for 60 of 191 months.

## The honest benchmark: is this better than luck?

Beating the cap-weighted NIFTY 500 can come from size or equal-weighting rather than from the ranking. The test that matters is where the ruleset lands inside the distribution of random portfolios drawn from the same eligible names on the same dates.

**What this null does and does not test.** The random portfolios are drawn from names that already passed every filter — above the 200-day average, liquid enough, no spike — and only the *ranking* is randomised. So the percentile below measures what the momentum score adds *on top of* the filters, which is the strict reading. It gives the score no credit for the filters' own contribution. The `6m+12m raw` rows in the parameter grid are what isolates the volatility divisor specifically. The random portfolios also follow the same market-regime filter, so they are in cash in the same months.

**Why this also controls for survivorship bias.** The random portfolios are drawn from the same reconstructed universe on the same dates. Whatever survivorship bias is left in that universe lifts them exactly as much as it lifts the strategy, so the percentile measures the ranking, not the data.

- 200 random 25-stock portfolios: median CAGR **6.3%**, 5th–95th percentile 4.0% to 8.3%.
- The ruleset's 14.9% sits at the **100th percentile** of that distribution.
- For reference the NIFTY 500 returned 11.3%, above the random median: the random portfolios share the strategy's months in cash and have no ranking edge, so the index is the easier bar here and the random distribution is the stricter one.

![Random-portfolio distribution](docs/charts/null_hist.png)

### Out-of-sample split

Everything before 2019-01-01 is in-sample; everything after is out-of-sample. Each window is scored against its own set of random portfolios.

| Window | CAGR | Sharpe | Max DD | NIFTY 500 | Random median | Percentile |
|---|---:|---:|---:|---:|---:|---:|
| In-sample (2011-01-31 → 2018-12-31) | 13.9% | 0.57 | -23.7% | 9.6% | 4.0% | **100th** |
| Out-of-sample (2019-01-01 → 2026-12-09) | 15.8% | 0.60 | -26.0% | 13.0% | 8.4% | **100th** |

## Parameter grid

20 settings: 5 portfolio sizes × 4 score definitions. Each is run over the full window and scored separately in-sample and out-of-sample. A result that only works at one setting is a curve fit.

![Parameter grid](docs/charts/param_grid.png)

| Score | Stocks | CAGR | Sharpe | Max DD | IS Sharpe | OOS Sharpe | Turnover/mo |
|---|---:|---:|---:|---:|---:|---:|---:|
| 6m / vol | 15 | 15.6% | 0.59 | -33.8% | 0.39 | 0.76 | 28% |
| 6m / vol | 20 | 14.8% | 0.55 | -31.6% | 0.35 | 0.73 | 28% |
| 6m / vol | 25 | 14.1% | 0.52 | -34.8% | 0.27 | 0.76 | 29% |
| 6m / vol | 30 | 14.2% | 0.54 | -32.6% | 0.28 | 0.78 | 31% |
| 6m / vol | 40 | 13.1% | 0.48 | -33.4% | 0.20 | 0.74 | 34% |
| 12m / vol | 15 | 16.8% | 0.69 | -31.3% | 0.67 | 0.72 | 21% |
| 12m / vol | 20 | 14.7% | 0.58 | -30.7% | 0.60 | 0.56 | 22% |
| 12m / vol | 25 | 15.6% | 0.65 | -30.2% | 0.62 | 0.69 | 23% |
| 12m / vol | 30 | 14.6% | 0.59 | -32.3% | 0.48 | 0.69 | 24% |
| 12m / vol | 40 | 14.9% | 0.62 | -32.6% | 0.49 | 0.74 | 28% |
| 6m+12m / vol | 15 | 15.0% | 0.55 | -35.5% | 0.45 | 0.64 | 23% |
| 6m+12m / vol | 20 | 15.8% | 0.63 | -30.6% | 0.65 | 0.62 | 24% |
| **6m+12m / vol** | 25 | 14.9% | 0.58 | -31.1% | 0.57 | 0.60 | 25% |
| 6m+12m / vol | 30 | 15.6% | 0.65 | -28.8% | 0.59 | 0.71 | 27% |
| 6m+12m / vol | 40 | 14.5% | 0.59 | -31.4% | 0.39 | 0.76 | 30% |
| 6m+12m raw | 15 | 16.4% | 0.59 | -41.7% | 0.37 | 0.79 | 23% |
| 6m+12m raw | 20 | 17.3% | 0.66 | -41.3% | 0.43 | 0.87 | 24% |
| 6m+12m raw | 25 | 16.0% | 0.60 | -38.3% | 0.41 | 0.77 | 25% |
| 6m+12m raw | 30 | 15.9% | 0.60 | -37.8% | 0.34 | 0.85 | 26% |
| 6m+12m raw | 40 | 15.0% | 0.56 | -38.3% | 0.23 | 0.87 | 30% |

- 20 of 20 settings beat the median random portfolio.
- Rank correlation between in-sample and out-of-sample Sharpe: **-0.71**.
- The best in-sample setting (12m / vol, 15 stocks) ranked #13 of 20 out-of-sample.

## Robustness

Same rules, one knob moved at a time.

| Variant | CAGR | Total | Max DD | Vol | Sharpe | Sortino | Beta | Alpha |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Base case (as specified) | 14.9% | 799% | -31.1% | 15.2% | 0.58 | 0.57 | 0.53 | 6.3% |
| Cost 50 bps/side | 13.5% | 640% | -32.8% | 15.2% | 0.49 | 0.48 | 0.52 | 5.0% |
| Cost 100 bps/side | 10.0% | 355% | -37.1% | 15.2% | 0.26 | 0.26 | 0.52 | 1.8% |
| No rank buffer | 15.4% | 867% | -29.4% | 15.3% | 0.61 | 0.59 | 0.53 | 6.8% |
| No market-regime filter | 20.4% | 1792% | -37.0% | 19.2% | 0.75 | 0.89 | 0.96 | 9.2% |
| Quarterly rebalance | 9.6% | 323% | -37.4% | 16.1% | 0.23 | 0.21 | 0.65 | 0.8% |
| Universe = top 200 | 13.1% | 604% | -25.2% | 14.3% | 0.50 | 0.49 | 0.52 | 4.5% |
| Universe = top 750 | 15.2% | 849% | -31.5% | 15.7% | 0.59 | 0.57 | 0.53 | 6.7% |

## Year by year

![Calendar-year returns](docs/charts/yearly.png)

| Year | Momentum 25 | NIFTY 500 |
|---|---:|---:|
| 2011 | 0.0% | -18.7% |
| 2012 | 14.9% | 31.8% |
| 2013 | -1.7% | 3.6% |
| 2014 | 68.7% | 37.8% |
| 2015 | 19.5% | -0.7% |
| 2016 | 16.0% | 3.8% |
| 2017 | 33.7% | 35.9% |
| 2018 | -20.5% | -3.4% |
| 2019 | -6.3% | 7.7% |
| 2020 | 31.6% | 16.7% |
| 2021 | 68.8% | 30.2% |
| 2022 | -7.2% | 3.0% |
| 2023 | 37.9% | 25.8% |
| 2024 | 20.1% | 15.2% |
| 2025 | -8.3% | 6.7% |
| 2026 | 9.0% | 1.5% |

*First and last years are partial.*

## Turnover and cost

- 191 monthly rebalances, 60 of them in cash.
- Cost per side: **30 bps** = stt 10, stamp duty 1.5, exchange sebi gst 0.5, slippage 18 (bps).
- The rank buffer cuts average monthly turnover from 33% to 25% of the book.
- Average **5.9 of 25 names replaced** each month (25% of the book).
- Total cost charged across the whole backtest: 29.0% of compounded value.
- At 100 bps/side the strategy still returns 10.0%.

## Current ranking

Top 25 as of 2026-12-09. Research output, not advice.

| # | Symbol | Company | Industry | Score | 6m−1m | 12m−1m | σ ann. | Rs Close |
|---:|---|---|---|---:|---:|---:|---:|---:|
| 1 | **SIGMAADV** | SIGMA ADVANCED SYSTEMS LTD. | Capital Goods | 4.13 | 113% | 348% | 57% | 1059.0 |
| 2 | **SHREEJISPG** | Shreeji Shipping Global Ltd. | Services | 3.18 | 83% | 162% | 41% | 931.2 |
| 3 | **LAURUSLABS** | Laurus Labs Ltd. | Healthcare | 3.00 | 62% | 128% | 33% | 2727.0 |
| 4 | **ANANDRATHI** | Anand Rathi Wealth Ltd. | Financial Services | 2.77 | 35% | 65% | 19% | 2443.9 |
| 5 | **SHILPAMED** | Shilpa Medicare Ltd. | Healthcare | 2.73 | 71% | 170% | 44% | 893.1 |
| 6 | **DIACABS** | Diamond Power Infrastructure Ltd. | Capital Goods | 2.69 | 91% | 159% | 49% | 395.0 |
| 7 | **SKYGOLD** | SKY GOLD AND DIAMONDS Ltd. | Consumer Durables | 2.50 | 80% | 187% | 52% | 894.1 |
| 8 | **THELEELA** | Leela Palaces Hotels & Resorts Ltd | Consumer Services | 2.23 | 64% | 68% | 33% | 710.0 |
| 9 | **ATHERENERG** | Ather Energy Ltd. | Automobile and Auto Compon | 2.23 | 72% | 148% | 48% | 2005.0 |
| 10 | **DIVISLAB** | Divi's Laboratories Ltd. | Healthcare | 2.20 | 54% | 57% | 28% | 12647.0 |
| 11 | **SANSERA** | Sansera Engineering Ltd. | Automobile and Auto Compon | 2.08 | 51% | 154% | 44% | 5393.8 |
| 12 | **SONACOMS** | Sona BLW Precision Forgings Ltd. | Automobile and Auto Compon | 2.05 | 52% | 80% | 33% | 976.5 |
| 13 | **ALIVUS** | Alivus Life Sciences Limited | Unclassified | 1.93 | 46% | 67% | 29% | 1399.7 |
| 14 | **PVRINOX** | PVR INOX Ltd. | Media Entertainment & Publ | 1.87 | 62% | 48% | 33% | 1691.4 |
| 15 | **CPPLUS** | Aditya Infotech Ltd. | Capital Goods | 1.66 | 19% | 172% | 43% | 4540.0 |
| 16 | **HFCL** | HFCL Ltd. | Telecommunication | 1.54 | 19% | 216% | 55% | 180.4 |
| 17 | **NAZARA** | Nazara Technologies Ltd. | Media Entertainment & Publ | 1.42 | 54% | 63% | 39% | 387.1 |
| 18 | **AKUMS** | Akums Drugs and Pharmaceuticals Lt | Healthcare | 1.34 | 35% | 76% | 35% | 907.8 |
| 19 | **BOSCHLTD** | Bosch Ltd. | Automobile and Auto Compon | 1.33 | 42% | 46% | 31% | 56540.0 |
| 20 | **PAYTM** | One 97 Communications Ltd. | Financial Services | 1.28 | 67% | 35% | 42% | 1719.9 |
| 21 | **SAILIFE** | Sai Life Sciences Ltd. | Healthcare | 1.27 | 34% | 80% | 37% | 2008.5 |
| 22 | **PGIL** | Pearl Global Industries Ltd. | Textiles | 1.22 | 61% | 59% | 46% | 1543.0 |
| 23 | **HAPPYFORGE** | Happy Forgings Ltd. | Capital Goods | 1.20 | 36% | 82% | 40% | 1859.0 |
| 24 | **SHYAMMETL** | Shyam Metalics and Energy Ltd. | Capital Goods | 1.15 | 27% | 57% | 30% | 1373.1 |
| 25 | **NYKAA** | FSN E-Commerce Ventures Ltd. | Consumer Services | 1.02 | 34% | 31% | 28% | 381.2 |

## Method

**The universe is rebuilt, not assumed.** Running this over *today's* NIFTY 500 would quietly delete every company that fell out of the index along the way — which is exactly the set that did badly — and inflate any long-only result. Instead:

- The candidate pool is the union of NIFTY 500, Total Market 750, Microcap 250 **and the full NSE equity list** — 2441 symbols, of which 2010 have usable price history and 2009 have point-in-time share counts.
- Index membership is rebuilt at every rebalance by ranking that pool on market cap computed from *that date's* price and *that date's* shares outstanding (a real shares-outstanding time series, not today's count projected backwards). Where Yahoo has no share count yet (common before ~2014), the remaining slots are filled by one-year average traded value on that date.
- Prices are split/bonus-adjusted daily closes, 2009-06-01 to 2026-12-09.

**Backtest assumptions.** Signals use data up to and including the rebalance close and the book is assumed established at that same close — one bar of optimism, which the 30.0 bps/side cost assumption is set generously to offset. Costs are charged on traded value at each rebalance, from the drifted weights, and cover STT, stamp duty, exchange fees and slippage. No leverage, no shorting, no stop losses; fully invested except when the regime filter moves the book to cash, which earns nothing in this model.

**No look-ahead.** `pytest` runs tests that rebuild every signal from data truncated at the signal date, and that scramble all prices after a cutoff, and check that no score, universe member, regime reading or portfolio choice before the cutoff changes.

## Caveats

- **The pool still has a floor.** A company delisted outright is absent from every current NSE file and cannot enter the pool at any date. The reconstruction removes most survivorship bias, not all of it.
- **Reconstructed membership is not official membership.** Market-cap ranking reproduces NSE's primary selection criterion but not its liquidity screens, cutoff buffers or review calendar, so names at the 500 boundary differ from the official list.
- **One market.** 15.85 years covers the 2011 and 2015–16 drawdowns, the COVID crash and recovery, a 2022 correction and a long mid-cap bull run — but no prolonged Indian bear market. Momentum's known failure mode is the sharp reversal that ends a downtrend, and this window is thin on those.
- **Backtests are not returns.** No live execution, no impact from trading real size in mid caps, no taxes.

## Reproducing

```bash
pip install -r requirements.txt
python scripts/fetch_data.py     # ~20 min, cached
python scripts/run_backtest.py   # writes data/results.json
python scripts/make_report.py    # writes REPORT.md + docs/charts/*.png
pytest                           # unit tests, incl. no-look-ahead
python scripts/build_site.py     # writes docs/index.html
python scripts/screen.py -n 25   # today's ranking
```

*Research and education only. Backtested results are hypothetical, contain no live execution, and are not a recommendation to buy or sell any security.*