import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Histogram, TimeChart } from '@/components/charts/charts'
import { SERIES, REFERENCE } from '@/components/charts/palette'
import { Empty, Loaded, PageHeader, Pane, SourceNote, TickerLink, TickerText, Warnings } from '@/components/common'
import { PortfolioPicker, WithPortfolio } from '@/components/PortfolioPicker'
import { Button } from '@/components/ui/button'
import { Select } from '@/components/ui/select'
import { Table, Td, Th, Tr } from '@/components/ui/table'
import { Segmented } from '@/components/ui/tabs'
import { useAuth } from '@/hooks/useAuth'
import { useRisk, useSelectedPortfolio } from '@/hooks/queries'
import type { Risk as RiskData, RiskMetricKey } from '@/types/api'
import { cn } from '@/utils/cn'
import { axisPercent, day, decimal, money, percent } from '@/utils/format'

const METRICS: { key: RiskMetricKey; label: string; format: (v: number | null) => string; meaning: string; limit: string }[] = [
  { key: 'daily_std', label: 'Daily standard deviation', format: (v) => percent(v, 2), meaning: 'The typical size of a daily move around the average.', limit: 'Counts gains and losses alike.' },
  { key: 'volatility', label: 'Yearly volatility', format: (v) => percent(v), meaning: 'Daily deviation scaled to a year (multiplied by the square root of 252).', limit: 'The scaling assumes days are independent; in stressed markets they are not.' },
  { key: 'sharpe', label: 'Sharpe ratio', format: (v) => decimal(v), meaning: 'Return above the risk-free rate for each unit of volatility.', limit: 'Unstable over short windows, and it punishes large gains too.' },
  { key: 'sortino', label: 'Sortino ratio', format: (v) => decimal(v), meaning: 'Like Sharpe, but only shortfalls below the risk-free rate count as risk.', limit: 'Rests on fewer observations, so it moves around more.' },
  { key: 'max_drawdown', label: 'Maximum drawdown', format: (v) => percent(v), meaning: 'The deepest fall from a peak within the window.', limit: 'One event in one period. The next fall can be deeper.' },
  { key: 'beta', label: 'Beta', format: (v) => decimal(v), meaning: 'How far the portfolio tends to move when the benchmark moves 1%.', limit: 'An average relationship that can change quickly.' },
]

/** Diverging scale: blue for negative, orange for positive, dark grey at zero. */
function correlationColor(v: number | null) {
  if (v === null) return 'transparent'
  const strength = Math.min(Math.abs(v), 1)
  return `color-mix(in oklab, ${v >= 0 ? '#c2571c' : '#2370cd'} ${Math.round(strength * 100)}%, #26324a)`
}

function Correlation({ data }: { data: RiskData['correlation'] }) {
  return (
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Correlation matrix">
      <table className="num border-separate border-spacing-0.5 text-[13px]">
        <thead><tr><th />{data.tickers.map((t) => <th key={t} scope="col" className="px-1 pb-1 font-normal text-soft">{t.replace('.SIM', '')}</th>)}</tr></thead>
        <tbody>
          {data.matrix.map((row, i) => (
            <tr key={data.tickers[i]}>
              <th scope="row" className="pr-2 text-left font-normal text-soft">{data.tickers[i].replace('.SIM', '')}</th>
              {row.map((v, j) => <td key={data.tickers[j]} title={`${data.tickers[i]} and ${data.tickers[j]}`} className={cn('h-9 min-w-12 text-center', i === j && 'text-muted')} style={{ background: i === j ? '#17233a' : correlationColor(v) }}>{decimal(v)}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function Results({ risk }: { risk: RiskData }) {
  const { var: v, assumptions: a, backtest: b } = risk
  const level = percent(v.confidence, v.confidence === 0.975 ? 1 : 0)
  const oneIn = Math.round(1 / (1 - v.confidence))
  const top = risk.contributions[0]
  return (
    <>
      <Warnings items={risk.warnings} />
      <div className="panes xl:grid-cols-12">
        <Pane title="Daily loss estimates" note={`${level} confidence, one trading day`} className="xl:col-span-5" flush>
          <div className="num px-4 pb-4">
            <p className="text-4xl font-semibold tracking-tight">{money(v.historical.amount, 0)}</p>
            <p className="mt-1 text-soft">On about 1 day in {oneIn}, the portfolio would have lost more than this ({percent(v.historical.pct, 2)}). On those days the average loss was <span className="font-medium text-ink">{money(v.cvar_historical.amount, 0)}</span>.</p>
          </div>
          <Table label="Loss estimates by method">
            <thead><tr><Th>Method</Th><Th right>Value at risk</Th><Th right>Expected shortfall (CVaR)</Th></tr></thead>
            <tbody>
              <Tr><Td>Historical returns</Td><Td right>{money(v.historical.amount, 0)}, {percent(v.historical.pct, 2)}</Td><Td right>{money(v.cvar_historical.amount, 0)}, {percent(v.cvar_historical.pct, 2)}</Td></Tr>
              <Tr><Td>Normal distribution</Td><Td right>{money(v.parametric.amount, 0)}, {percent(v.parametric.pct, 2)}</Td><Td right>{money(v.cvar_parametric.amount, 0)}, {percent(v.cvar_parametric.pct, 2)}</Td></Tr>
              <Tr><Td>Adjusted for skew and fat tails</Td><Td right>{money(v.cornish_fisher.amount, 0)}, {percent(v.cornish_fisher.pct, 2)}</Td><Td right>–</Td></Tr>
            </tbody>
          </Table>
          <p className="px-4 py-3 text-[13px] text-muted">Value at risk says how often, not how bad: losses beyond it can be far larger. It assumes the window resembles the future.</p>
        </Pane>
        <Pane title="Distribution of daily returns" note="Days beyond the loss estimate are red" className="xl:col-span-7">
          <Histogram bins={risk.distribution} height={300} markers={[{ value: -v.historical.pct, label: 'VaR' }, { value: -v.cvar_historical.pct, label: 'CVaR' }]} />
        </Pane>

        <Pane title="Risk measures" className="xl:col-span-12" flush>
          <Table label="Risk measures" className="[&_td]:whitespace-normal">
            <thead><tr><Th>Measure</Th><Th right>Portfolio</Th><Th right>Benchmark</Th><Th>What it means</Th><Th>Limits</Th></tr></thead>
            <tbody>{METRICS.map((m) => <Tr key={m.key}><Td className="min-w-44 font-medium">{m.label}</Td><Td right className="font-semibold">{m.format(risk.metrics[m.key])}</Td><Td right>{m.format(risk.benchmark_metrics[m.key])}</Td><Td className="min-w-64 text-soft">{m.meaning}</Td><Td className="min-w-64 text-muted">{m.limit}</Td></Tr>)}</tbody>
          </Table>
        </Pane>

        <Pane title="Drawdown" className="xl:col-span-6" note={risk.metrics.max_drawdown ? `Deepest on ${day(risk.drawdown_dates.trough)}. ${risk.drawdown_dates.recovered ? `Recovered by ${day(risk.drawdown_dates.recovered)}.` : 'Not yet recovered.'}` : undefined}>
          <TimeChart area label="Fall from the previous peak" height={230} data={risk.drawdowns.map((d) => ({ x: d.date, value: d.value }))} format={(x) => percent(x)} axisFormat={axisPercent} series={[{ key: 'value', label: 'Below peak', color: '#f0646a' }]} />
        </Pane>
        <Pane title="Rolling volatility" note="30-day windows, scaled to a year" className="xl:col-span-6">
          <TimeChart label="Rolling volatility" height={230} data={risk.rolling_volatility.map((d) => ({ x: d.date, portfolio: d.portfolio, benchmark: d.benchmark }))} format={(x) => percent(x)} axisFormat={axisPercent} series={[{ key: 'portfolio', label: 'Portfolio', color: SERIES[0] }, { key: 'benchmark', label: risk.benchmark, color: REFERENCE, dashed: true }]} />
        </Pane>

        <Pane title="Where the risk comes from" className="xl:col-span-6" flush note={top && <><TickerText ticker={top.ticker} /> is {percent(top.weight, 0)} of the value and {percent(top.risk_share, 0)} of the variance</>}>
          <Table label="Risk contribution by holding">
            <thead><tr><Th>Holding</Th><Th right>Weight</Th><Th right>Share of risk</Th><Th className="w-1/4"><span className="sr-only">Bar</span></Th><Th right>Volatility</Th><Th right>Beta</Th></tr></thead>
            <tbody>{risk.contributions.map((c) => (
              <Tr key={c.ticker}><Td><TickerLink ticker={c.ticker} /></Td><Td right>{percent(c.weight)}</Td><Td right className="font-medium">{percent(c.risk_share)}</Td>
                <Td><div className="relative h-3 min-w-20"><span className="absolute inset-y-0 left-0 rounded-r-sm bg-accent" style={{ width: `${Math.max(0, c.risk_share / Math.max(top.risk_share, 0.01)) * 100}%` }} /><span className="absolute -inset-y-0.5 w-0.5 bg-ink" title="Weight" style={{ left: `min(${(c.weight / Math.max(top.risk_share, 0.01)) * 100}%, 100% - 2px)` }} /></div></Td>
                <Td right>{percent(c.volatility)}</Td><Td right>{decimal(c.beta)}</Td></Tr>
            ))}</tbody>
          </Table>
          <p className="px-4 py-3 text-[13px] text-muted">The bar is the share of risk; the white tick is the weight. A bar past its tick adds more risk than its size suggests.</p>
        </Pane>
        <Pane title="Correlation of daily returns" note="1 means moving together, 0 unrelated, −1 opposite" className="xl:col-span-6"><Correlation data={risk.correlation} /><p className="mt-3 text-[13px] text-muted">Correlations tend to rise in a sell-off, just when spreading risk matters most.</p></Pane>

        <Pane title="If the benchmark falls" note="Beta multiplied by the size of the fall" className="xl:col-span-5" flush>
          <Table label="Benchmark shock estimates"><thead><tr><Th>Benchmark move</Th><Th right>Estimated change</Th><Th right>Amount</Th></tr></thead>
            <tbody>{risk.stress.map((s) => <Tr key={s.shock}><Td>{percent(s.shock, 0)}</Td><Td right>{percent(s.pct)}</Td><Td right className="text-down">{money(s.amount, 0)}</Td></Tr>)}</tbody></Table>
          <p className="px-4 py-3 text-[13px] text-muted">A straight-line estimate. It leaves out company-specific losses.</p>
        </Pane>
        <Pane title="Does the loss estimate hold up?" className="xl:col-span-7">
          {b ? (
            <>
              <p className="max-w-2xl">Each day’s return was tested against value at risk measured only from the 126 days before it. Losses went past the estimate on <strong>{b.breaches}</strong> of {b.observations} days; about <strong>{decimal(b.expected, 1)}</strong> were expected.</p>
              <p className={cn('mt-2 font-medium', b.consistent ? 'text-up' : 'text-warn')}>{b.consistent ? 'The number of breaches is consistent with the model.' : 'The number of breaches does not fit the model. Treat the estimate with caution.'}</p>
              <p className="mt-2 text-[13px] text-muted">Kupiec proportion-of-failures test, p-value {decimal(b.p_value, 3)}, 5% significance. With few observations the test can miss a weak model.</p>
            </>
          ) : <p className="text-soft">The test needs at least 186 daily returns. Choose a longer window.</p>}
        </Pane>
      </div>
      <SourceNote meta={risk.meta}>{a.observations} daily returns, {day(a.start)} to {day(a.end)}. {a.returns}. {a.weights}. {a.frequency}. Risk-free rate {percent(a.risk_free_rate, 2)}.</SourceNote>
    </>
  )
}

export default function RiskPage() {
  const { user } = useAuth()
  const choice = useSelectedPortfolio()
  const [confidence, setConfidence] = useState('0.95')
  const [lookback, setLookback] = useState(String(user?.lookback_days ?? 252))
  const query = useRisk(choice.id, { confidence: Number(confidence), lookback: Number(lookback) })
  const empty = (reason: string) => <div className="border border-line bg-panel"><Empty title="No risk to measure yet" action={<Button asChild><Link to="/portfolio?add=1">Add a transaction</Link></Button>}>{reason}</Empty></div>
  return (
    <>
      <PageHeader title="Risk Analytics" description="What today’s holdings would have gone through over the chosen window."
        actions={<>
          <PortfolioPicker choice={choice} />
          <Select label="Window" className="w-32" value={lookback} onChange={setLookback} options={[{ value: '126', label: '6 months' }, { value: '252', label: '1 year' }, { value: '504', label: '2 years' }, { value: '756', label: '3 years' }]} />
          <Segmented label="Confidence" value={confidence} onChange={setConfidence} options={[{ value: '0.9', label: '90%' }, { value: '0.95', label: '95%' }, { value: '0.99', label: '99%' }]} />
        </>} />
      <WithPortfolio choice={choice} empty={empty('Create a portfolio and add a holding first.')}>
        {() => <Loaded query={query} height="h-[32rem]">{(r) => r.available ? <Results risk={r} /> : empty(r.reason)}</Loaded>}
      </WithPortfolio>
    </>
  )
}
