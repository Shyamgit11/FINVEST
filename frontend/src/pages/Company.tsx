import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ColumnChart } from '@/components/charts/charts'
import { SERIES } from '@/components/charts/palette'
import { PriceChart } from '@/components/charts/PriceChart'
import { ErrorNote, Loaded, MetricValue, PageHeader, Pane, Row, Rows, SourceNote, TickerLink, WatchButton } from '@/components/common'
import { NewsList } from '@/components/NewsList'
import { TransactionDialog } from '@/components/TransactionDialog'
import { Button } from '@/components/ui/button'
import { Table, Td, Th, Tr } from '@/components/ui/table'
import { Segmented, Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useCompany, useHistory, useNews, usePeers, useSelectedPortfolio, useStatements } from '@/hooks/queries'
import type { Company, Snapshot } from '@/types/api'
import { cn } from '@/utils/cn'
import { axisPercent, compactMoney, day, money, multiple, percent, signedMoney, tone } from '@/utils/format'

type Range = '1M' | '3M' | '6M' | '1Y' | '3Y'
const RANGES: Range[] = ['1M', '3M', '6M', '1Y', '3Y']

function Metrics({ company, keys }: { company: Company; keys: string[] }) {
  return <Rows>{keys.map((k) => <Row key={k} label={company.metrics[k].label}><MetricValue metric={company.metrics[k]} currency={company.profile.currency} /></Row>)}</Rows>
}

function Financials({ ticker, currency }: { ticker: string; currency: string }) {
  const [frequency, setFrequency] = useState<'annual' | 'quarterly'>('annual')
  const query = useStatements(ticker, frequency)
  const ratio = (a: number | null, b: number | null) => (a === null || !b ? null : a / b)
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3 py-4">
        <Segmented label="Frequency" value={frequency} onChange={setFrequency} options={[{ value: 'annual', label: 'Annual' }, { value: 'quarterly', label: 'Quarterly' }]} />
        <Button variant="link" size="bare" asChild><Link to={`/statements?ticker=${encodeURIComponent(ticker)}`}>Open full statements</Link></Button>
      </div>
      <Loaded query={query} height="h-96">
        {({ periods }) => {
          const lag = frequency === 'annual' ? 1 : 4
          const rows = periods.map((p, i) => ({
            x: p.label, revenue: p.revenue, net_income: p.net_income,
            growth: i >= lag && periods[i - lag].revenue && p.revenue !== null ? p.revenue / periods[i - lag].revenue! - 1 : null,
            gross: ratio(p.gross_profit, p.revenue), operating: ratio(p.operating_income, p.revenue), net: ratio(p.net_income, p.revenue),
            cash: p.cash, debt: p.total_debt, equity: p.total_equity, fcf: p.free_cash_flow, ocf: p.operating_cash_flow,
          }))
          const amount = (v: number | null) => compactMoney(v, currency)
          const growth = rows.filter((r) => r.growth !== null)
          return (
            <div className="panes lg:grid-cols-2">
              <Pane title="Revenue and net income"><ColumnChart label="Revenue and net income" data={rows} format={amount} series={[{ key: 'revenue', label: 'Revenue', color: SERIES[0] }, { key: 'net_income', label: 'Net income', color: SERIES[2] }]} /></Pane>
              <Pane title="Revenue growth" note="Against the same period a year earlier"><ColumnChart label="Revenue growth" signed data={growth} format={(v) => percent(v, 1, true)} axisFormat={axisPercent} series={[{ key: 'growth', label: 'Growth', color: SERIES[0] }]} /></Pane>
              <Pane title="Margins" note="Share of revenue"><ColumnChart label="Margins" data={rows} format={(v) => percent(v)} axisFormat={axisPercent} series={[{ key: 'gross', label: 'Gross', color: SERIES[0] }, { key: 'operating', label: 'Operating', color: SERIES[1] }, { key: 'net', label: 'Net', color: SERIES[2] }]} /></Pane>
              <Pane title="Balance sheet" note="At the end of each period"><ColumnChart label="Cash, debt and equity" data={rows} format={amount} series={[{ key: 'cash', label: 'Cash', color: SERIES[0] }, { key: 'debt', label: 'Total debt', color: SERIES[1] }, { key: 'equity', label: 'Equity', color: SERIES[2] }]} /></Pane>
            </div>
          )
        }}
      </Loaded>
    </>
  )
}

const PEER_COLUMNS: { key: keyof Snapshot; label: string; format: (v: number | null) => string }[] = [
  { key: 'pe', label: 'P/E', format: multiple }, { key: 'ev_ebitda', label: 'EV/EBITDA', format: multiple }, { key: 'pb', label: 'P/B', format: multiple }, { key: 'ps', label: 'P/S', format: multiple },
  { key: 'revenue_growth', label: 'Revenue growth', format: (v) => percent(v) }, { key: 'operating_margin', label: 'Operating margin', format: (v) => percent(v) }, { key: 'roe', label: 'ROE', format: (v) => percent(v) }, { key: 'debt_to_equity', label: 'Debt/equity', format: multiple },
]

function PeerTable({ ticker }: { ticker: string }) {
  const query = usePeers(ticker)
  return (
    <Loaded query={query} height="h-64">
      {({ peers, medians, scope }) => (
        <div className="mt-4 border border-line bg-panel">
          <p className="px-4 py-3 text-soft">Compared with: {scope}. A dash means the figure is missing or not meaningful, for example a price to earnings ratio without a profit.</p>
          <Table label="Valuation against peers">
            <thead><tr><Th>Company</Th><Th right>Market cap</Th>{PEER_COLUMNS.map((c) => <Th key={c.key} right>{c.label}</Th>)}</tr></thead>
            <tbody>
              {peers.map((p) => (
                <Tr key={p.ticker} className={cn(p.ticker === ticker && 'bg-raised')}>
                  <Td className="max-w-56"><TickerLink ticker={p.ticker} name={p.name} /></Td><Td right>{compactMoney(p.market_cap)}</Td>
                  {PEER_COLUMNS.map((c) => <Td key={c.key} right>{c.format(p[c.key] as number | null)}</Td>)}
                </Tr>
              ))}
              <Tr><Td className="font-medium">Median</Td><Td /> {PEER_COLUMNS.map((c) => <Td key={c.key} right className="font-medium">{c.format(medians[c.key])}</Td>)}</Tr>
            </tbody>
          </Table>
        </div>
      )}
    </Loaded>
  )
}

function CompanyView({ company }: { company: Company }) {
  const { profile, quote, meta } = company
  const [range, setRange] = useState<Range>('1Y')
  const [type, setType] = useState<'candles' | 'line'>('candles')
  const [adding, setAdding] = useState(false)
  const history = useHistory(profile.ticker, range)
  const news = useNews(profile.ticker)
  const portfolio = useSelectedPortfolio()
  const place = (quote.price - company.low_52w) / (company.high_52w - company.low_52w || 1)
  const encoded = encodeURIComponent(profile.ticker)
  return (
    <>
      <PageHeader
        title={profile.name}
        description={<>{profile.ticker}, {[profile.sector, profile.industry].filter(Boolean).join(', ')}</>}
        actions={<>
          <WatchButton ticker={profile.ticker} />
          {portfolio.selected && <Button variant="outline" onClick={() => setAdding(true)}>Add to portfolio</Button>}
          <Button asChild><Link to={`/analyst?ticker=${encoded}`}>Ask the analyst</Link></Button>
        </>}
      />
      <div className="panes xl:grid-cols-12">
        <Pane className="xl:col-span-9">
          <div className="mb-3 flex flex-wrap items-start justify-between gap-3">
            <div className="num">
              <p className="text-3xl font-semibold tracking-tight">{money(quote.price, 2, profile.currency)}</p>
              <p className={tone(quote.change)}>{signedMoney(quote.change)} ({percent(quote.change_pct, 2, true)}) <span className="text-muted">close {day(quote.as_of)}</span></p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Segmented label="Chart type" value={type} onChange={setType} options={[{ value: 'candles', label: 'Candles' }, { value: 'line', label: 'Line' }]} />
              <Segmented label="Range" value={range} onChange={setRange} options={RANGES.map((r) => ({ value: r, label: r }))} />
            </div>
          </div>
          <Loaded query={history} height="h-80">{(h) => <PriceChart bars={h.bars} type={type} label={`${profile.name} daily prices`} />}</Loaded>
        </Pane>
        <Pane className="xl:col-span-3">
          <Metrics company={company} keys={['market_cap', 'pe', 'pb', 'ev_ebitda', 'dividend_yield', 'eps', 'roe', 'debt_to_equity']} />
          <div className="mt-3">
            <div className="flex justify-between text-[13px] text-muted"><span>52-week low</span><span>High</span></div>
            <div className="relative my-2 h-1 bg-line"><span className="absolute -top-1 size-3 -translate-x-1/2 rotate-45 bg-link" style={{ left: `${Math.min(Math.max(place, 0), 1) * 100}%` }} /></div>
            <div className="num flex justify-between text-[13px]"><span>{money(company.low_52w)}</span><span>{money(company.high_52w)}</span></div>
          </div>
        </Pane>
      </div>

      <Tabs defaultValue="summary" className="mt-6">
        <TabsList aria-label="Company sections">
          <TabsTrigger value="summary">Key figures</TabsTrigger><TabsTrigger value="financials">Financial performance</TabsTrigger>
          <TabsTrigger value="peers">Valuation against peers</TabsTrigger><TabsTrigger value="news">News</TabsTrigger>
        </TabsList>
        <TabsContent value="summary" className="mt-4">
          <div className="panes md:grid-cols-2 xl:grid-cols-4">
            <Pane title="Results" note={company.metrics.revenue.period}><Metrics company={company} keys={['revenue', 'revenue_growth', 'ebitda', 'net_income', 'free_cash_flow']} /></Pane>
            <Pane title="Profitability"><Metrics company={company} keys={['gross_margin', 'operating_margin', 'net_margin', 'roe', 'roa']} /></Pane>
            <Pane title="Balance sheet" note={company.metrics.debt_to_equity.period}><Metrics company={company} keys={['debt_to_equity', 'current_ratio', 'interest_cover', 'fcf_margin']} /></Pane>
            <Pane title="About"><p className="text-soft">{profile.description ?? 'No description is available.'}</p><p className="mt-3 text-[13px] text-muted">Point at a dotted figure, or tap it, to see what it means and how it was worked out.</p></Pane>
          </div>
        </TabsContent>
        <TabsContent value="financials"><Financials ticker={profile.ticker} currency={profile.currency} /></TabsContent>
        <TabsContent value="peers"><PeerTable ticker={profile.ticker} /></TabsContent>
        <TabsContent value="news" className="mt-4 border border-line bg-panel p-4"><Loaded query={news}>{(n) => <NewsList items={n} summaries />}</Loaded></TabsContent>
      </Tabs>
      <SourceNote meta={meta}>Statements: {profile.source}{profile.source_date && `, dated ${day(profile.source_date)}`}.</SourceNote>
      {portfolio.selected && <TransactionDialog open={adding} onOpenChange={setAdding} portfolioId={portfolio.id} portfolioName={portfolio.selected.name} initialTicker={profile.ticker} />}
    </>
  )
}

export default function CompanyPage() {
  const { ticker = '' } = useParams()
  const query = useCompany(ticker.toUpperCase())
  if (query.isError) return <><PageHeader title={ticker.toUpperCase()} /><div className="border border-line bg-panel"><ErrorNote error={query.error} onRetry={() => query.refetch()} /></div></>
  return <Loaded query={query} height="h-[32rem]">{(c) => <CompanyView key={c.profile.ticker} company={c} />}</Loaded>
}
