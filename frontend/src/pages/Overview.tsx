import { useState } from 'react'
import { Link } from 'react-router-dom'
import { DivergingBars, RankedBars, Sparkline, TimeChart, ColumnChart } from '@/components/charts/charts'
import { SERIES, REFERENCE } from '@/components/charts/palette'
import { Empty, Loaded, PageHeader, Pane, Row, Rows, SourceNote, TickerLink, TickerText, Warnings } from '@/components/common'
import { NewsList } from '@/components/NewsList'
import { PortfolioPicker, WithPortfolio } from '@/components/PortfolioPicker'
import { Button } from '@/components/ui/button'
import { Table, Td, Th, Tr } from '@/components/ui/table'
import { Segmented } from '@/components/ui/tabs'
import { useIndices, useNews, usePerformance, useRisk, useSelectedPortfolio, useSummary, useTransactions, useWatchlist } from '@/hooks/queries'
import type { PortfolioSummary } from '@/types/api'
import { cn } from '@/utils/cn'
import { axisPercent, compactMoney, day, decimal, money, percent, quantity, signedMoney, tone } from '@/utils/format'
import { rebase } from '@/utils/series'

type Window = '1M' | '6M' | '1Y' | 'All'
const WINDOWS: Record<Window, number> = { '1M': 21, '6M': 126, '1Y': 252, All: Infinity }

function IndexStrip() {
  const query = useIndices()
  return (
    <Loaded query={query} height="h-12" className="mb-5 border border-line bg-panel">
      {(indices) => (
        <ul className={cn('panes mb-5 grid-cols-2', indices.length > 2 && 'xl:grid-cols-4')} aria-label="Market indices">
          {indices.map((i) => (
            <li key={i.ticker} className="flex items-center justify-between gap-3 px-4 py-2.5">
              <div className="num min-w-0">
                <p className="truncate text-soft">{i.name}</p>
                <p><span className="font-medium">{decimal(i.price)}</span> <span className={cn('ml-1', tone(i.change_pct))}>{percent(i.change_pct, 2, true)}</span></p>
              </div>
              <span className="hidden sm:block"><Sparkline values={i.sparkline} label={`${i.name}, last 60 sessions`} /></span>
            </li>
          ))}
        </ul>
      )}
    </Loaded>
  )
}

function Hero({ summary, id }: { summary: PortfolioSummary; id: string }) {
  const performance = usePerformance(id)
  const [window, setWindow] = useState<Window>('1Y')
  return (
    <Pane className="xl:col-span-8">
      <div className="flex flex-wrap items-start justify-between gap-4 pt-1">
        <div>
          <p className="text-soft">Portfolio value</p>
          <p className="num text-4xl font-semibold tracking-tight">{money(summary.value)}</p>
          <p className={cn('num mt-1', tone(summary.day_change))}>{signedMoney(summary.day_change)} ({percent(summary.day_change_pct, 2, true)}) <span className="text-muted">last session</span></p>
        </div>
        <Segmented label="Chart range" value={window} onChange={setWindow} options={(Object.keys(WINDOWS) as Window[]).map((w) => ({ value: w, label: w }))} />
      </div>
      <div className="mt-4">
        <Loaded query={performance} height="h-72">
          {(p) => (
            <TimeChart
              label={`Portfolio return compared with ${p.benchmark}`} data={rebase(p.series, WINDOWS[window])} zero height={290}
              format={(v) => percent(v, 1, true)} axisFormat={axisPercent}
              series={[{ key: 'portfolio', label: 'Portfolio', color: SERIES[0] }, { key: 'benchmark', label: p.benchmark, color: REFERENCE, dashed: true }]}
            />
          )}
        </Loaded>
      </div>
    </Pane>
  )
}

function Dashboard({ id }: { id: string }) {
  const summary = useSummary(id)
  const performance = usePerformance(id)
  const risk = useRisk(id, { confidence: 0.95 })
  const transactions = useTransactions(id)
  const watchlist = useWatchlist()
  const news = useNews()
  return (
    <Loaded query={summary} height="h-[32rem]">
      {(s) => !s.holdings.length && !s.closed.length ? (
        <div className="panes xl:grid-cols-2">
          <Pane><Empty title="Your portfolio is empty" action={<Button asChild><Link to="/portfolio?add=1">Add a transaction</Link></Button>}>Record what you bought, when and at what price. Value, returns and risk are worked out from there.</Empty></Pane>
          <Pane title="Market news"><Loaded query={news}>{(n) => <NewsList items={n} limit={5} />}</Loaded></Pane>
        </div>
      ) : (
        <>
          <Warnings items={s.warnings} />
          <div className="panes xl:grid-cols-12">
            <Hero summary={s} id={id} />
            <Pane title="Returns and risk" className="xl:col-span-4">
              <Rows>
                <Row label="Total gain" sub={`${percent(s.total_return_pct, 1, true)} of money invested`}><span className={tone(s.total_return)}>{signedMoney(s.total_return, 0)}</span></Row>
                <Row label="Unrealised"><span className={tone(s.unrealised)}>{signedMoney(s.unrealised, 0)}</span></Row>
                <Row label="Realised"><span className={tone(s.realised)}>{signedMoney(s.realised, 0)}</span></Row>
                {risk.data?.available ? (
                  <>
                    <Row label="Volatility, a year" sub={`${percent(risk.data.benchmark_metrics.volatility)} for the benchmark`}>{percent(risk.data.metrics.volatility)}</Row>
                    <Row label="Beta">{decimal(risk.data.metrics.beta)}</Row>
                    <Row label="Loss on a 1-in-20 day" sub="Historical value at risk, 95%">{money(risk.data.var.historical.amount, 0)}</Row>
                  </>
                ) : <p className="py-2 text-[13px] text-muted">{risk.data ? risk.data.reason : risk.isError ? risk.error.message : 'Measuring risk'}</p>}
              </Rows>
              <Button variant="link" size="bare" asChild className="mt-2"><Link to="/risk">Open risk analytics</Link></Button>
            </Pane>

            <Pane title="Allocation" className="xl:col-span-4">
              <RankedBars format={(v) => percent(v)} rows={s.holdings.filter((h) => h.weight).slice(0, 8).map((h) => ({ key: h.ticker, label: <TickerText ticker={h.ticker} />, value: h.weight!, note: compactMoney(h.value) }))} />
            </Pane>
            <Pane title="Sectors" className="xl:col-span-4">
              <RankedBars format={(v) => percent(v)} rows={s.sectors.map((x) => ({ key: x.name, label: x.name, value: x.weight, note: compactMoney(x.value) }))} />
            </Pane>
            <Pane title="Best and worst holdings" note="Unrealised gain on cost" className="xl:col-span-4">
              <DivergingBars format={(v) => percent(v, 1, true)} rows={[...s.holdings].filter((h) => h.unrealised_pct !== null).sort((a, b) => b.unrealised_pct! - a.unrealised_pct!)
                .filter((_, i, all) => i < 4 || i >= all.length - 4).map((h) => ({ key: h.ticker, label: <TickerLink ticker={h.ticker} />, value: h.unrealised_pct! }))} />
            </Pane>

            <Pane title="Monthly returns" note="Portfolio against benchmark, last 12 months" className="xl:col-span-8">
              <Loaded query={performance} height="h-56">
                {(p) => (
                  <ColumnChart label="Monthly returns" height={230} xLabel="Month" xFormat={(m) => day(`${m}-01`, 'month')} format={(v) => percent(v, 1, true)} axisFormat={axisPercent}
                    data={p.monthly.slice(-12).map((m) => ({ x: m.month, portfolio: m.portfolio, benchmark: m.benchmark }))}
                    series={[{ key: 'portfolio', label: 'Portfolio', color: SERIES[0] }, { key: 'benchmark', label: p.benchmark, color: '#64748f' }]} />
                )}
              </Loaded>
            </Pane>
            <Pane title="Watchlist" className="xl:col-span-4" flush actions={<Button variant="link" size="bare" asChild><Link to="/watchlist">Open</Link></Button>}>
              <Loaded query={watchlist}>
                {(rows) => rows.length ? (
                  <Table label="Watchlist"><tbody>
                    {rows.slice(0, 6).map((r) => (
                      <Tr key={r.ticker}>
                        <Td className="max-w-40"><TickerLink ticker={r.ticker} name={r.name} /></Td>
                        <Td><Sparkline values={r.sparkline} width={64} label={`${r.name}, last 60 sessions`} /></Td>
                        <Td right>{money(r.quote?.price)}<span className={cn('block', tone(r.quote?.change_pct))}>{percent(r.quote?.change_pct, 2, true)}</span></Td>
                      </Tr>
                    ))}
                  </tbody></Table>
                ) : <Empty title="Nothing on your watchlist">Open a company and choose “Add to watchlist”.</Empty>}
              </Loaded>
            </Pane>

            <Pane title="Recent transactions" className="xl:col-span-6" flush actions={<Button variant="link" size="bare" asChild><Link to="/portfolio?tab=transactions">See all</Link></Button>}>
              <Loaded query={transactions}>
                {(rows) => (
                  <Table label="Recent transactions">
                    <thead><tr><Th>Date</Th><Th>Company</Th><Th>Type</Th><Th right>Shares</Th><Th right>Price</Th></tr></thead>
                    <tbody>{rows.slice(0, 7).map((t) => <Tr key={t.id}><Td>{day(t.trade_date)}</Td><Td><TickerLink ticker={t.ticker} /></Td><Td>{t.kind[0] + t.kind.slice(1).toLowerCase()}</Td><Td right>{quantity(t.quantity)}</Td><Td right>{money(t.price)}</Td></Tr>)}</tbody>
                  </Table>
                )}
              </Loaded>
            </Pane>
            <Pane title="Market news" className="xl:col-span-6" actions={<Button variant="link" size="bare" asChild><Link to="/markets">All market news</Link></Button>}>
              <Loaded query={news}>{(n) => <NewsList items={n} limit={5} />}</Loaded>
            </Pane>
          </div>
          <SourceNote meta={s.meta}>Returns are time-weighted, so deposits do not distort them.</SourceNote>
        </>
      )}
    </Loaded>
  )
}

export default function Overview() {
  const choice = useSelectedPortfolio()
  return (
    <>
      <PageHeader title="Overview" actions={<PortfolioPicker choice={choice} />} />
      <IndexStrip />
      <WithPortfolio choice={choice} empty={<div className="border border-line bg-panel"><Empty title="No portfolio yet" action={<Button asChild><Link to="/portfolio">Create a portfolio</Link></Button>} /></div>}>
        {(id) => <Dashboard key={id} id={id} />}
      </WithPortfolio>
    </>
  )
}
