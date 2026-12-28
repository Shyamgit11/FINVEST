import { Pencil, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { toast } from 'sonner'
import { Sparkline } from '@/components/charts/charts'
import { CompanyPicker } from '@/components/CompanyPicker'
import { Empty, Loaded, PageHeader, TickerLink } from '@/components/common'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Field } from '@/components/ui/label'
import { Table, Td, Th, Tr } from '@/components/ui/table'
import { useSetWatched, useWatchlist } from '@/hooks/queries'
import type { WatchlistRow } from '@/types/api'
import { compactMoney, money, multiple, percent, tone } from '@/utils/format'

export default function Watchlist() {
  const query = useWatchlist()
  const change = useSetWatched()
  const [editing, setEditing] = useState<WatchlistRow | null>(null)
  const add = (ticker: string) => {
    if (query.data?.some((r) => r.ticker === ticker)) return toast(`${ticker} is already on your watchlist`)
    change.mutate({ ticker, watched: true }, { onSuccess: () => toast.success(`${ticker} added to your watchlist`), onError: (e) => toast.error(e.message) })
  }
  return (
    <>
      <PageHeader title="Watchlist" description="Companies to keep an eye on, with a note on why." actions={<CompanyPicker className="w-72" value="" onChange={add} placeholder="Add a company" label="Add a company" />} />
      <div className="border border-line bg-panel">
        <Loaded query={query} height="h-72">
          {(rows) => rows.length ? (
            <Table label="Watchlist">
              <thead><tr><Th>Company</Th><Th>60 sessions</Th><Th right>Price</Th><Th right>Last session</Th><Th right>Market cap</Th><Th right>P/E</Th><Th right>ROE</Th><Th>Note</Th><Th><span className="sr-only">Actions</span></Th></tr></thead>
              <tbody>{rows.map((r) => (
                <Tr key={r.ticker}>
                  <Td className="max-w-60"><TickerLink ticker={r.ticker} name={r.name} /></Td><Td><Sparkline values={r.sparkline} label={`${r.name}, last 60 sessions`} /></Td>
                  <Td right className="font-medium">{money(r.quote?.price)}</Td><Td right className={tone(r.quote?.change_pct)}>{percent(r.quote?.change_pct, 2, true)}</Td>
                  <Td right>{compactMoney(r.snapshot?.market_cap)}</Td><Td right>{multiple(r.snapshot?.pe)}</Td><Td right>{percent(r.snapshot?.roe)}</Td>
                  <Td className="min-w-48 whitespace-normal text-soft">{r.note}</Td>
                  <Td right>
                    <Button variant="ghost" size="icon" className="size-7" aria-label={`Edit note for ${r.ticker}`} onClick={() => setEditing(r)}><Pencil /></Button>
                    <Button variant="ghost" size="icon" className="size-7" aria-label={`Remove ${r.ticker}`} onClick={() => change.mutate({ ticker: r.ticker, watched: false }, { onSuccess: () => toast.success(`${r.ticker} removed`, { action: { label: 'Undo', onClick: () => change.mutate({ ticker: r.ticker, watched: true, note: r.note }) } }), onError: (e) => toast.error(e.message) })}><Trash2 /></Button>
                  </Td>
                </Tr>
              ))}</tbody>
            </Table>
          ) : <Empty title="Nothing here yet">Search for a company above to add it.</Empty>}
        </Loaded>
      </div>
      <Dialog open={!!editing} onOpenChange={(o) => !o && setEditing(null)} title={`Note for ${editing?.ticker}`}>
        <form className="grid gap-4" onSubmit={(e) => { e.preventDefault(); if (editing) change.mutate({ ticker: editing.ticker, watched: true, note: String(new FormData(e.currentTarget).get('note')) }, { onSuccess: () => { setEditing(null); toast.success('Note saved') }, onError: (x) => toast.error(x.message) }) }}>
          <Field id="note" label="Why are you watching it?"><Input id="note" name="note" maxLength={280} defaultValue={editing?.note} /></Field>
          <div className="flex justify-end"><Button type="submit" disabled={change.isPending}>Save note</Button></div>
        </form>
      </Dialog>
    </>
  )
}
