import { Download } from 'lucide-react'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { CompanyPicker } from '@/components/CompanyPicker'
import { Empty, Loaded, PageHeader, SourceNote } from '@/components/common'
import { Button } from '@/components/ui/button'
import { Table, Td, Th, Tr } from '@/components/ui/table'
import { Segmented, Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useStatements, useStatus } from '@/hooks/queries'
import type { Period, StatementLine, Statements as Data } from '@/types/api'
import { cn } from '@/utils/cn'
import { decimal, day, millions, percent, tone } from '@/utils/format'
import { save, toCsv } from '@/utils/download'

type View = 'amount' | 'common' | 'growth'
type Section = 'income' | 'balance' | 'cash'
interface Line { key: StatementLine; label: string; total?: boolean; indent?: boolean; plain?: 'eps' | 'shares' }

const LINES: Record<Section, { title: string; base: StatementLine; baseLabel: string; lines: Line[] }> = {
  income: { title: 'Income statement', base: 'revenue', baseLabel: 'revenue', lines: [
    { key: 'revenue', label: 'Revenue', total: true }, { key: 'cost_of_revenue', label: 'Cost of revenue', indent: true }, { key: 'gross_profit', label: 'Gross profit', total: true },
    { key: 'research_development', label: 'Research and development', indent: true }, { key: 'selling_general_admin', label: 'Selling, general and administrative', indent: true }, { key: 'depreciation_amortization', label: 'Depreciation and amortisation', indent: true },
    { key: 'operating_income', label: 'Operating income', total: true }, { key: 'interest_expense', label: 'Interest expense', indent: true }, { key: 'pretax_income', label: 'Income before tax' }, { key: 'income_tax', label: 'Income tax', indent: true },
    { key: 'net_income', label: 'Net income', total: true }, { key: 'ebitda', label: 'EBITDA' }, { key: 'eps', label: 'Earnings per share', plain: 'eps' }, { key: 'diluted_shares', label: 'Shares (millions)', plain: 'shares' } ] },
  balance: { title: 'Balance sheet', base: 'total_assets', baseLabel: 'total assets', lines: [
    { key: 'cash', label: 'Cash', indent: true }, { key: 'receivables', label: 'Receivables', indent: true }, { key: 'inventory', label: 'Inventory', indent: true }, { key: 'current_assets', label: 'Current assets' },
    { key: 'property_plant_equipment', label: 'Property, plant and equipment', indent: true }, { key: 'goodwill_intangibles', label: 'Goodwill and intangibles', indent: true }, { key: 'total_assets', label: 'Total assets', total: true },
    { key: 'payables', label: 'Payables', indent: true }, { key: 'short_term_debt', label: 'Short-term debt', indent: true }, { key: 'current_liabilities', label: 'Current liabilities' }, { key: 'long_term_debt', label: 'Long-term debt', indent: true },
    { key: 'total_debt', label: 'Total debt' }, { key: 'total_liabilities', label: 'Total liabilities', total: true }, { key: 'total_equity', label: 'Shareholders’ equity', total: true } ] },
  cash: { title: 'Cash flow', base: 'revenue', baseLabel: 'revenue', lines: [
    { key: 'operating_cash_flow', label: 'Cash from operations', total: true }, { key: 'capital_expenditure', label: 'Capital expenditure', indent: true }, { key: 'free_cash_flow', label: 'Free cash flow', total: true },
    { key: 'dividends_paid', label: 'Dividends paid', indent: true }, { key: 'share_repurchases', label: 'Share repurchases', indent: true }, { key: 'net_borrowing', label: 'Net borrowing', indent: true }, { key: 'net_change_in_cash', label: 'Change in cash', total: true } ] },
}

function growth(periods: Period[], i: number, key: StatementLine, lag: number): number | null {
  const now = periods[i][key]
  const before = periods[i - lag]?.[key]
  // Growth from zero or a negative number has no useful meaning.
  return now === null || before === null || before === undefined || before <= 0 ? null : now / before - 1
}

function StatementTable({ data, section, view }: { data: Data; section: Section; view: View }) {
  const { base, title, lines } = LINES[section]
  const lag = data.frequency === 'annual' ? 1 : 4
  const all = data.periods
  const from = view === 'growth' ? Math.min(lag, all.length) : Math.max(0, all.length - 8)
  const shown = all.map((_, i) => i).slice(from)
  if (!shown.length) return <Empty title="Not enough periods to compare" />
  const cell = (line: Line, i: number) => {
    const p = all[i]
    const value = p[line.key]
    if (view === 'growth') { const g = growth(all, i, line.key, lag); return <span className={tone(g)}>{percent(g, 1, true)}</span> }
    if (line.plain === 'eps') return view === 'common' ? '' : decimal(value)
    if (line.plain === 'shares') return view === 'common' ? '' : millions(value)
    return view === 'common' ? percent(value === null || !p[base] ? null : value / p[base]!) : millions(value)
  }
  return (
    <Table label={title}>
      <thead>
        <tr><Th className="sticky left-0 z-10 min-w-52 bg-panel">{view === 'amount' ? `${all[0].currency} millions` : 'Percent'}</Th>{shown.map((i) => <Th key={i} right className="text-ink">{all[i].label}<span className="block font-normal text-muted">to {day(all[i].period_end)}</span></Th>)}</tr>
      </thead>
      <tbody>
        {lines.map((l) => (
          <Tr key={l.key} className={l.total ? 'font-semibold' : ''}>
            <Td className={cn('sticky left-0 z-10 bg-panel', l.indent && 'pl-8! text-soft', l.total && 'border-edge')}>{l.label}</Td>
            {shown.map((i) => <Td key={i} right className={l.total ? 'border-edge' : ''}>{cell(l, i)}</Td>)}
          </Tr>
        ))}
        <Tr><Td className="sticky left-0 z-10 bg-panel text-muted">Results published</Td>{shown.map((i) => <Td key={i} right className="text-muted">{day(all[i].reported_on)}</Td>)}</Tr>
      </tbody>
    </Table>
  )
}

export default function Statements() {
  const [params, setParams] = useSearchParams()
  const status = useStatus()
  const ticker = (params.get('ticker') ?? (status.data?.data.mode === 'demo' ? 'HLDN.SIM' : '')).toUpperCase()
  const [frequency, setFrequency] = useState<'annual' | 'quarterly'>('annual')
  const [section, setSection] = useState<Section>('income')
  const [view, setView] = useState<View>('amount')
  const query = useStatements(ticker, frequency)

  const download = (d: Data) => {
    const lines = Object.values(LINES).flatMap((s) => s.lines)
    const rows = [['Item', ...d.periods.map((p) => p.label)], ['Period end', ...d.periods.map((p) => p.period_end)], ...lines.map((l) => [l.label, ...d.periods.map((p) => p[l.key])]), ['Source', d.meta.label, d.periods[0]?.source ?? '']]
    save(`${d.ticker}-${frequency}-statements.csv`, toCsv(rows), 'text/csv')
  }

  return (
    <>
      <PageHeader title="Financial Statements" description={query.data && query.data.ticker === ticker ? <>{query.data.name}. <Link to={`/companies/${encodeURIComponent(ticker)}`} className="text-link hover:underline">Company page</Link></> : 'Choose a company to read its reported accounts.'}
        actions={<>
          <CompanyPicker className="w-64" value={ticker} onChange={(t) => setParams({ ticker: t })} />
          {query.data && <Button variant="outline" onClick={() => download(query.data)}><Download />Download CSV</Button>}
        </>} />
      {!ticker ? <div className="border border-line bg-panel"><Empty title="No company selected">Search for a company above.</Empty></div> : (
        <div className="border border-line bg-panel">
          <Tabs value={section} onValueChange={(v) => setSection(v as Section)}>
            <TabsList className="px-4" aria-label="Statement">{(Object.keys(LINES) as Section[]).map((s) => <TabsTrigger key={s} value={s}>{LINES[s].title}</TabsTrigger>)}</TabsList>
          </Tabs>
          <div className="flex flex-wrap justify-between gap-3 px-4 py-3">
            <Segmented label="Frequency" value={frequency} onChange={setFrequency} options={[{ value: 'annual', label: 'Annual' }, { value: 'quarterly', label: 'Quarterly' }]} />
            <Segmented label="Show as" value={view} onChange={setView} options={[{ value: 'amount', label: 'Amounts' }, { value: 'common', label: `% of ${LINES[section].baseLabel}` }, { value: 'growth', label: 'Yearly growth' }]} />
          </div>
          <Loaded query={query} height="h-96">{(d) => d.periods.length ? <StatementTable data={d} section={section} view={view} /> : <Empty title="No statements are available for this company" />}</Loaded>
        </div>
      )}
      {query.data && <SourceNote meta={query.data.meta}>Statements: {query.data.periods.at(-1)?.source}. A dash means the item was not reported. Brackets mark negative amounts.</SourceNote>}
    </>
  )
}
