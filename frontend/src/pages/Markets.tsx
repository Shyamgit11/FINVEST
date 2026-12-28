import { useState } from 'react'
import { DivergingBars, Sparkline } from '@/components/charts/charts'
import { PriceChart } from '@/components/charts/PriceChart'
import { Empty, Loaded, PageHeader, Pane, SourceNote, TickerLink } from '@/components/common'
import { NewsList } from '@/components/NewsList'
import { Table, Td, Th, Tr } from '@/components/ui/table'
import { Segmented } from '@/components/ui/tabs'
import { useEarnings, useHistory, useIndices, useMovers, useNews, useSectors } from '@/hooks/queries'
import type { Movers } from '@/types/api'
import { cn } from '@/utils/cn'
import { byUnit, day, decimal, money, percent, tone } from '@/utils/format'

type Range = '3M' | '1Y' | '3Y'
type Span = 'day_pct' | 'month_pct' | 'ytd_pct'

export default function Markets() {
  const indices = useIndices()
  const [chosen, setChosen] = useState('')
  const [range, setRange] = useState<Range>('1Y')
  const [mover, setMover] = useState<keyof Movers>('gainers')
  const [span, setSpan] = useState<Span>('day_pct')
  const index = indices.data?.find((i) => i.ticker === chosen) ?? indices.data?.[0]
  const history = useHistory(index?.ticker ?? '', range)
  const movers = useMovers()
  const sectors = useSectors()
  const news = useNews()
  const earnings = useEarnings()

  return (
    <>
      <PageHeader title="Markets" description="Index levels, the largest moves, sector results and what companies reported." />
      <div className="panes xl:grid-cols-12">
        <Pane title="Indices" className="xl:col-span-4" flush>
          <Loaded query={indices}>
            {(rows) => (
              <ul>
                {rows.map((i) => (
                  <li key={i.ticker}>
                    <button type="button" aria-pressed={i.ticker === index?.ticker} onClick={() => setChosen(i.ticker)}
                      className={cn('flex w-full items-center justify-between gap-3 border-l-2 px-4 py-3 text-left', i.ticker === index?.ticker ? 'border-link bg-raised' : 'border-transparent hover:bg-raised/60')}>
                      <span className="min-w-0"><span className="block font-medium">{i.name}</span><span className="block truncate text-[13px] text-muted">{i.description}</span></span>
                      <Sparkline values={i.sparkline} width={64} label={`${i.name}, last 60 sessions`} />
                      <span className="num w-20 shrink-0 text-right">{decimal(i.price)}<span className={cn('block text-[13px]', tone(i.change_pct))}>{percent(i.change_pct, 2, true)}</span></span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </Loaded>
        </Pane>
        <Pane title={index?.name ?? 'Index chart'} className="xl:col-span-8" actions={<Segmented label="Range" value={range} onChange={setRange} options={[{ value: '3M', label: '3M' }, { value: '1Y', label: '1Y' }, { value: '3Y', label: '3Y' }]} />}>
          <Loaded query={history} height="h-80">{(h) => <PriceChart bars={h.bars} type="line" height={300} label={`${index?.name} daily closes`} />}</Loaded>
        </Pane>

        <Pane title="Movers" className="xl:col-span-6" flush actions={<Segmented label="Movers" value={mover} onChange={setMover} options={[{ value: 'gainers', label: 'Gainers' }, { value: 'losers', label: 'Losers' }, { value: 'active', label: 'Most traded' }]} />}>
          <Loaded query={movers}>
            {(m) => (
              <Table label="Market movers">
                <thead><tr><Th>Company</Th><Th right>Price</Th><Th right>Change</Th><Th right>Volume</Th></tr></thead>
                <tbody>{m[mover].map((q) => <Tr key={q.ticker}><Td className="max-w-52"><TickerLink ticker={q.ticker} name={q.name} /></Td><Td right>{money(q.price)}</Td><Td right className={tone(q.change_pct)}>{percent(q.change_pct, 2, true)}</Td><Td right>{byUnit(q.volume, 'count')}</Td></Tr>)}</tbody>
              </Table>
            )}
          </Loaded>
        </Pane>
        <Pane title="Sectors" note="Simple average of member companies" className="xl:col-span-6" actions={<Segmented label="Period" value={span} onChange={setSpan} options={[{ value: 'day_pct', label: 'Day' }, { value: 'month_pct', label: 'Month' }, { value: 'ytd_pct', label: 'Year to date' }]} />}>
          <Loaded query={sectors}>
            {(rows) => rows.length
              ? <DivergingBars format={(v) => percent(v, 1, true)} rows={[...rows].sort((a, b) => b[span] - a[span]).map((r) => ({ key: r.sector, label: r.sector, value: r[span] }))} />
              : <p className="text-soft">The current data provider does not publish sector results.</p>}
          </Loaded>
        </Pane>

        <Pane title="News" className="xl:col-span-7"><Loaded query={news}>{(n) => <NewsList items={n} summaries limit={10} />}</Loaded></Pane>
        <Pane title="Upcoming results" className="xl:col-span-5" flush>
          <Loaded query={earnings}>
            {(rows) => rows.length ? (
              <Table label="Upcoming results">
                <thead><tr><Th>Date</Th><Th>Company</Th><Th right>Quarter end</Th></tr></thead>
                <tbody>{rows.slice(0, 14).map((e) => <Tr key={e.ticker + e.report_date}><Td>{day(e.report_date)}</Td><Td className="max-w-48"><TickerLink ticker={e.ticker} name={e.name} /></Td><Td right>{day(e.period_end, 'short')}</Td></Tr>)}</tbody>
              </Table>
            ) : <Empty title="No results are scheduled" />}
          </Loaded>
        </Pane>
      </div>
      {history.data && <SourceNote meta={history.data.meta} />}
    </>
  )
}
