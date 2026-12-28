# Financial calculations

Code: `backend/app/quantitative/risk.py`, `backend/app/analytics/portfolio.py`, `backend/app/analytics/ratios.py`. Each formula has a test against hand-worked numbers.

## Conventions

- Daily simple returns from closing prices: `r = P(t) / P(t-1) - 1`.
- 252 trading days a year. Sample standard deviation (`n - 1`).
- The yearly risk-free rate becomes daily by `(1 + rf)^(1/252) - 1`. The default is 4% and each user can change it.
- At least 30 observations for VaR and yearly statistics.

## Portfolio

**Cost.** Average-cost method. Purchase fees raise cost, sale fees reduce proceeds.

```
realised gain   = shares sold x sale price - fees - shares sold x average cost
unrealised gain = shares held x price - remaining cost
total gain      = realised + unrealised + dividends
```

**Time-weighted return.** Purchases count at the start of the day and sales at the end, so new money does not look like performance:

```
r(t) = (closing value + sale proceeds + dividends) / (previous value + purchase cost) - 1
```

Fees are inside these amounts, so returns are after costs. Linking the daily returns gives the total return.

**CAGR** `= (1 + total return)^(365.25 / days) - 1`, shown only after a full year.

**Money-weighted return.** The yearly rate that sets the present value of all cash flows and the final value to zero. Needs 90 days.

**Contribution.** Unrealised gain of a holding divided by the cost of all holdings. The column sums to the portfolio's unrealised percentage.

## Risk

Risk uses today's holdings: current weights applied to each asset's past returns, rebalanced daily. It answers "what would this portfolio have gone through", which differs from the portfolio's own history.

| Measure | Formula |
|---|---|
| Volatility | `stdev(r) x sqrt(252)` |
| Sharpe | `mean(r - rf) / stdev(r - rf) x sqrt(252)` |
| Sortino | `mean(r - rf) / sqrt(mean(min(r - rf, 0)^2)) x sqrt(252)`, over all days |
| Maximum drawdown | Smallest `wealth / running peak - 1`; the starting value counts as a peak |
| Beta | `cov(r, benchmark) / var(benchmark)` on shared dates |
| Historical VaR | Loss at the `1 - confidence` quantile |
| Normal VaR | `-(mean + z x stdev)` |
| Cornish-Fisher VaR | Normal VaR with `z` adjusted for skewness and excess kurtosis |
| Historical CVaR | Average loss on days at or beyond the VaR quantile |
| Risk contribution | `w(i) x (covariance x w)(i) / portfolio variance`; sums to 100% |
| Market shock | `beta x shock` |

VaR and CVaR are positive losses over one trading day.

**Backtest.** For each day, VaR is estimated from the previous 126 days only and compared with what happened. Kupiec's test asks whether the number of breaches fits the confidence level. A p-value under 5% is reported as a poor fit. The test counts breaches; it does not detect clustering.

## Company ratios

Figures cover the last four reported quarters, or the latest fiscal year without quarterly data.

| Ratio | Formula |
|---|---|
| ROE, ROA | Net income / average of opening and closing equity or assets |
| Debt to equity | Total debt / equity |
| P/E | Price / earnings per share |
| P/B, P/S | Market capitalisation / equity, or / revenue |
| EV to EBITDA | (Market capitalisation + total debt - cash) / EBITDA |
| Free cash flow | Cash from operations - capital expenditure |

A ratio has no value when an input is missing ("n/a") or when the base is zero or negative ("n/m"). The reason is shown next to it. Peer medians need at least three values.

With Alpha Vantage, earnings per share uses the balance sheet share count, because the feed has no diluted count.
