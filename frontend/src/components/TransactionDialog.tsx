import { useQuery } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Field } from '@/components/ui/label'
import { Segmented } from '@/components/ui/tabs'
import { useAddTransaction } from '@/hooks/queries'
import { api } from '@/services/api'
import type { TransactionKind } from '@/types/api'
import { day, money } from '@/utils/format'
import { CompanyPicker } from './CompanyPicker'

const localToday = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60_000).toISOString().slice(0, 10)
const utcToday = () => new Date().toISOString().slice(0, 10)
/** The server checks dates in UTC, so the latest date on offer must be valid there too. */
const latestDate = () => (localToday() < utcToday() ? localToday() : utcToday())

export function TransactionDialog({ portfolioId, portfolioName, open, onOpenChange, initialTicker = '' }: {
  portfolioId: string; portfolioName: string; open: boolean; onOpenChange: (open: boolean) => void; initialTicker?: string
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title="Add transaction" description={`Recorded in ${portfolioName}.`}>
      <TransactionForm portfolioId={portfolioId} initialTicker={initialTicker} onDone={() => onOpenChange(false)} />
    </Dialog>
  )
}

function TransactionForm({ portfolioId, initialTicker, onDone }: { portfolioId: string; initialTicker: string; onDone: () => void }) {
  const [kind, setKind] = useState<TransactionKind>('BUY')
  const [ticker, setTicker] = useState(initialTicker)
  const [date, setDate] = useState(latestDate)
  const [quantity, setQuantity] = useState('')
  const [price, setPrice] = useState('')
  const [fees, setFees] = useState('')
  const add = useAddTransaction(portfolioId)
  const dividend = kind === 'DIVIDEND'

  const close = useQuery({
    queryKey: ['close', ticker, date],
    queryFn: ({ signal }) => api.get<{ date: string; close: number }>(`/companies/${encodeURIComponent(ticker)}/close?on=${date}`, signal),
    enabled: !!ticker && !!date && !dividend,
    retry: false,
  })
  const total = (Number(quantity) || 0) * (Number(price) || 0) + (kind === 'BUY' ? 1 : -1) * (Number(fees) || 0)

  const submit = (e: FormEvent) => {
    e.preventDefault()
    add.mutate({ ticker, kind, trade_date: date, quantity: Number(quantity), price: Number(price), fees: Number(fees) || 0 }, {
      onSuccess: () => { toast.success('Transaction added'); onDone() },
    })
  }

  return (
    <form onSubmit={submit} className="grid gap-4">
      <Segmented label="Type" value={kind} onChange={setKind} options={[{ value: 'BUY', label: 'Buy' }, { value: 'SELL', label: 'Sell' }, { value: 'DIVIDEND', label: 'Dividend' }]} />
      <Field id="tx-ticker" label="Company"><CompanyPicker id="tx-ticker" value={ticker} onChange={setTicker} /></Field>
      <div className="grid grid-cols-2 gap-4">
        <Field id="tx-date" label={dividend ? 'Payment date' : 'Trade date'}><Input id="tx-date" type="date" required min="1990-01-01" max={latestDate()} value={date} onChange={(e) => setDate(e.target.value)} /></Field>
        <Field id="tx-quantity" label="Shares"><Input id="tx-quantity" type="number" inputMode="decimal" required min="0.000001" step="any" value={quantity} onChange={(e) => setQuantity(e.target.value)} /></Field>
        <Field id="tx-price" label={dividend ? 'Dividend per share' : 'Price per share'}
          hint={!dividend && close.data && <>Close on {day(close.data.date, 'short')}: <Button variant="link" size="bare" className="text-[13px]" onClick={() => setPrice(String(close.data.close))}>use {money(close.data.close)}</Button></>}>
          <Input id="tx-price" type="number" inputMode="decimal" required min="0.000001" step="any" value={price} onChange={(e) => setPrice(e.target.value)} />
        </Field>
        <Field id="tx-fees" label="Fees" hint="Commission and taxes."><Input id="tx-fees" type="number" inputMode="decimal" min="0" step="any" placeholder="0.00" value={fees} onChange={(e) => setFees(e.target.value)} /></Field>
      </div>
      {add.isError && <p role="alert" className="text-down">{add.error.message}</p>}
      <div className="flex items-center justify-between border-t border-line pt-4">
        <p className="num text-soft">{kind === 'BUY' ? 'Total cost' : 'Cash received'} <span className="ml-1 font-medium text-ink">{money(total)}</span></p>
        <Button type="submit" disabled={!ticker || add.isPending}>Add transaction</Button>
      </div>
    </form>
  )
}
