import { Bookmark, SlidersHorizontal, X } from 'lucide-react'
import { useMemo, useState, type FormEvent } from 'react'
import { toast } from 'sonner'
import { Empty, Loaded, PageHeader, SourceNote, TickerLink, WatchButton } from '@/components/common'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Field } from '@/components/ui/label'
import { Checkbox } from '@/components/ui/misc'
import { SortableTh, Table, Td, Th, Tr } from '@/components/ui/table'
import { useChange, useDebounced, useSavedScreens, useScreen } from '@/hooks/queries'
import { api } from '@/services/api'
import type { Filters, SavedScreen, Snapshot } from '@/types/api'
import { cn } from '@/utils/cn'
import { isReversed, RANGE_FIELDS, toFilters, toRangeText, type RangeText } from '@/utils/filters'
import { compactMoney, money, multiple, percent, tone } from '@/utils/format'

type Column = 'name' | 'price' | 'change_pct' | 'market_cap' | 'pe' | 'revenue_growth' | 'roe' | 'debt_to_equity' | 'operating_margin' | 'net_margin' | 'dividend_yield'
const COLUMNS: { key: Column; label: string; format: (v: number | null) => string }[] = [
  { key: 'price', label: 'Price', format: (v) => money(v) }, { key: 'change_pct', label: 'Last session', format: (v) => percent(v, 2, true) }, { key: 'market_cap', label: 'Market cap', format: (v) => compactMoney(v) },
  { key: 'pe', label: 'P/E', format: multiple }, { key: 'revenue_growth', label: 'Revenue growth', format: (v) => percent(v) }, { key: 'roe', label: 'ROE', format: (v) => percent(v) }, { key: 'debt_to_equity', label: 'Debt/equity', format: multiple },
  { key: 'operating_margin', label: 'Operating margin', format: (v) => percent(v) }, { key: 'net_margin', label: 'Net margin', format: (v) => percent(v) }, { key: 'dividend_yield', label: 'Dividend yield', format: (v) => percent(v) },
]

function SaveDialog({ filters, open, onClose }: { filters: Filters; open: boolean; onClose: () => void }) {
  const save = useChange((name: string) => api.post<SavedScreen>('/screens', { name, filters }), ['screens'])
  const submit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    save.mutate(String(new FormData(e.currentTarget).get('name')), { onSuccess: () => { toast.success('Filter saved'); onClose() } })
  }
  return (
    <Dialog open={open} onOpenChange={(o) => { if (!o) { save.reset(); onClose() } }} title="Save this filter">
      <form onSubmit={submit} className="grid gap-4">
        <Field id="screen-name" label="Name" error={save.isError ? save.error.message : undefined}><Input id="screen-name" name="name" required maxLength={80} /></Field>
        <div className="flex justify-end"><Button type="submit" disabled={save.isPending}>Save filter</Button></div>
      </form>
    </Dialog>
  )
}

export default function Screener() {
  const [search, setSearch] = useState('')
  const [sectors, setSectors] = useState<string[]>([])
  const [ranges, setRanges] = useState<RangeText>({})
  const [sort, setSort] = useState<Column>('market_cap')
  const [descending, setDescending] = useState(true)
  const [open, setOpen] = useState(false)
  const [saving, setSaving] = useState(false)
  const saved = useSavedScreens()
  const removeSaved = useChange((id: string) => api.delete(`/screens/${id}`), ['screens'])

  // A reversed range is explained next to its fields and left out of the request.
  const valid = useMemo(() => Object.fromEntries(Object.entries(ranges).filter(([, r]) => !isReversed(r))) as RangeText, [ranges])
  const filters = useMemo(() => toFilters(search, sectors, valid), [search, sectors, valid])
  const query = useScreen(useDebounced(filters, 200), sort, descending)
  const active = Object.keys(filters).length - 2 + (sectors.length ? 1 : 0) + (search ? 1 : 0)

  const setRange = (key: keyof RangeText, side: 'min' | 'max', value: string) => setRanges((r) => ({ ...r, [key]: { min: '', max: '', ...r[key], [side]: value } }))
  const clear = () => { setSearch(''); setSectors([]); setRanges({}) }
  const apply = (s: SavedScreen) => { setSearch(s.filters.search); setSectors(s.filters.sectors); setRanges(toRangeText(s.filters)) }
  const onSort = (c: Column) => { if (c === sort) setDescending(!descending); else { setSort(c); setDescending(c !== 'name') } }

  return (
    <>
      <PageHeader title="Stock Screener" description="Set limits and the list updates as you type. A company with a missing figure never passes a limit on that figure."
        actions={<>
          <Button variant="outline" className="lg:hidden" aria-expanded={open} onClick={() => setOpen(!open)}><SlidersHorizontal />Filters{active > 0 && ` (${active})`}</Button>
          <Button variant="outline" disabled={!active} onClick={() => setSaving(true)}><Bookmark />Save filter</Button>
        </>} />
      {!!saved.data?.length && (
        <ul className="mb-4 flex flex-wrap gap-2" aria-label="Saved filters">
          {saved.data.map((s) => (
            <li key={s.id} className="flex items-center rounded-md border border-edge">
              <button type="button" className="py-1 pr-1 pl-3 hover:underline" onClick={() => apply(s)}>{s.name}</button>
              <Button variant="ghost" size="icon" className="size-7" aria-label={`Delete saved filter ${s.name}`} onClick={() => removeSaved.mutate(s.id, { onError: (e) => toast.error(e.message) })}><X /></Button>
            </li>
          ))}
        </ul>
      )}
      <div className="panes lg:grid-cols-[17rem_minmax(0,1fr)]">
        <aside className={cn('p-4', !open && 'hidden lg:block')} aria-label="Filters">
          <div className="mb-3 flex min-h-8 items-center justify-between"><h2 className="font-semibold">Filters</h2>{active > 0 && <Button variant="link" size="bare" onClick={clear}>Clear all</Button>}</div>
          <Field id="screen-search" label="Name, ticker or industry"><Input id="screen-search" type="search" value={search} maxLength={60} onChange={(e) => setSearch(e.target.value)} /></Field>
          <div className="mt-4 grid gap-3">
            {RANGE_FIELDS.map((f) => (
              <fieldset key={f.key}>
                <legend className="mb-1 text-[13px] text-soft">{f.label} <span className="text-muted">{f.unit}</span></legend>
                <div className="grid grid-cols-2 gap-2">
                  {(['min', 'max'] as const).map((side) => <Input key={side} type="number" step="any" className="num h-8" placeholder={side === 'min' ? 'From' : 'To'} aria-label={`${f.label} ${side === 'min' ? 'from' : 'to'}`} aria-invalid={isReversed(ranges[f.key]) || undefined} value={ranges[f.key]?.[side] ?? ''} onChange={(e) => setRange(f.key, side, e.target.value)} />)}
                </div>
                {isReversed(ranges[f.key]) && <p role="alert" className="mt-1 text-[13px] text-down">“From” is larger than “to”.</p>}
              </fieldset>
            ))}
          </div>
          {!!query.data?.sectors.length && (
            <fieldset className="mt-4"><legend className="mb-1 text-[13px] text-soft">Sector</legend>
              {query.data.sectors.map((s) => <Checkbox key={s} checked={sectors.includes(s)} onChange={(on) => setSectors(on ? [...sectors, s] : sectors.filter((x) => x !== s))}>{s}</Checkbox>)}
            </fieldset>
          )}
        </aside>
        <div>
          <Loaded query={query} height="h-[32rem]">
            {(r) => (
              <>
                <p className="px-4 py-3 text-soft" role="status">{r.total} of {r.universe_size} companies{active > 0 && ' match'}</p>
                {r.rows.length ? (
                  <Table label="Screener results">
                    <thead><tr><Th><span className="sr-only">Watchlist</span></Th><SortableTh column="name" sort={sort} descending={descending} onSort={onSort}>Company</SortableTh>{COLUMNS.map((c) => <SortableTh key={c.key} column={c.key} sort={sort} descending={descending} onSort={onSort} right>{c.label}</SortableTh>)}</tr></thead>
                    <tbody>
                      {r.rows.map((row: Snapshot) => (
                        <Tr key={row.ticker}>
                          <Td className="w-8 pr-0"><WatchButton ticker={row.ticker} compact /></Td>
                          <Td className="max-w-56"><TickerLink ticker={row.ticker} name={row.name} /></Td>
                          {COLUMNS.map((c) => <Td key={c.key} right className={c.key === 'change_pct' ? tone(row.change_pct) : undefined}>{c.format(row[c.key as keyof Snapshot] as number | null)}</Td>)}
                        </Tr>
                      ))}
                    </tbody>
                  </Table>
                ) : r.universe_size ? <Empty title="No company matches" action={<Button variant="outline" onClick={clear}>Clear all filters</Button>}>Widen a range or remove a sector.</Empty>
                  : <Empty title="Nothing to screen yet">{r.coverage_note}</Empty>}
              </>
            )}
          </Loaded>
        </div>
      </div>
      {query.data && <SourceNote meta={query.data.meta}>{query.data.coverage_note}</SourceNote>}
      <SaveDialog filters={filters} open={saving} onClose={() => setSaving(false)} />
    </>
  )
}
