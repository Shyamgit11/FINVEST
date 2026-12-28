import { MoreHorizontal, Plus, Trash2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router-dom'
import { toast } from 'sonner'
import { ColumnChart, TimeChart } from '@/components/charts/charts'
import { SERIES, REFERENCE } from '@/components/charts/palette'
import { Empty, Loaded, PageHeader, Pane, Row, Rows, SourceNote, TickerLink, Warnings } from '@/components/common'
import { PortfolioPicker, WithPortfolio } from '@/components/PortfolioPicker'
import { TransactionDialog } from '@/components/TransactionDialog'
import { Button } from '@/components/ui/button'
import { ConfirmDialog, Dialog } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Field } from '@/components/ui/label'
import { Table, Td, Th, Tr } from '@/components/ui/table'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useChange, useComparison, usePerformance, useSelectedPortfolio, useSummary, useTransactions } from '@/hooks/queries'
import { api } from '@/services/api'
import type { Portfolio, PortfolioSummary, Transaction } from '@/types/api'
import { cn } from '@/utils/cn'
import { axisPercent, compactMoney, day, decimal, money, percent, quantity, signedMoney, tone } from '@/utils/format'

function Holdings({ summary, onAdd }: { summary: PortfolioSummary; onAdd: () => void }) {
  if (!summary.holdings.length && !summary.closed.length) {
    return <Empty title="No holdings yet" action={<Button onClick={onAdd}>Add transaction</Button>}>Add your first purchase to start tracking value and returns.</Empty>
  }
  return (
    <>
      <Table label="Holdings">
        <thead><tr><Th>Company</Th><Th right>Shares</Th><Th right>Average cost</Th><Th right>Price</Th><Th right>Value</Th><Th right>Last session</Th><Th right>Unrealised</Th><Th right>Weight</Th><Th right>Contribution</Th></tr></thead>
        <tbody>
          {summary.holdings.map((h) => (
            <Tr key={h.ticker}>
              <Td className="max-w-60"><TickerLink ticker={h.ticker} name={h.name} /></Td>
              <Td right>{quantity(h.quantity)}</Td><Td right>{money(h.average_cost)}</Td><Td right>{money(h.price)}</Td><Td right className="font-medium">{money(h.value, 0)}</Td>
              <Td right className={tone(h.day_change)}>{signedMoney(h.day_change, 0)}<span className="block">{percent(h.day_change_pct, 2, true)}</span></Td>
              <Td right className={tone(h.unrealised)}>{signedMoney(h.unrealised, 0)}<span className="block">{percent(h.unrealised_pct, 1, true)}</span></Td>
              <Td right>{percent(h.weight)}</Td><Td right className={tone(h.contribution)}>{percent(h.contribution, 2, true)}</Td>
            </Tr>
          ))}
        </tbody>
      </Table>
      {summary.closed.length > 0 && (
        <>
          <h3 className="px-4 pt-5 pb-1 font-semibold">Closed positions</h3>
          <Table label="Closed positions"><thead><tr><Th>Company</Th><Th right>Realised gain</Th><Th right>Dividends</Th></tr></thead>
            <tbody>{summary.closed.map((h) => <Tr key={h.ticker}><Td><TickerLink ticker={h.ticker} name={h.name} /></Td><Td right className={tone(h.realised)}>{signedMoney(h.realised)}</Td><Td right>{money(h.dividends)}</Td></Tr>)}</tbody></Table>
        </>
      )}
      <p className="px-4 py-3 text-[13px] text-muted">Contribution is each holding’s share of the portfolio’s unrealised percentage gain. The column adds up to {percent(summary.unrealised_pct, 2, true)}.</p>
    </>
  )
}

function PerformanceTab({ id }: { id: string }) {
  const query = usePerformance(id)
  return (
    <Loaded query={query} height="h-96">
      {(p) => p.series.length === 0 ? <div className="border border-line bg-panel"><Empty title="No performance to show">Add a purchase first.</Empty></div> : (
        <>
          <Warnings items={p.warnings} />
          <div className="panes xl:grid-cols-12">
            <Pane title="Growth against the benchmark" note={`Time-weighted return since ${day(p.start)}`} className="xl:col-span-8">
              <TimeChart label="Cumulative return" zero height={300} format={(v) => percent(v, 1, true)} axisFormat={axisPercent} data={p.series.map((s) => ({ x: s.date, portfolio: s.return, benchmark: s.benchmark }))}
                series={[{ key: 'portfolio', label: 'Portfolio', color: SERIES[0] }, { key: 'benchmark', label: p.benchmark, color: REFERENCE, dashed: true }]} />
            </Pane>
            <Pane title="Return figures" className="xl:col-span-4" flush>
              <Table label="Return figures">
                <thead><tr><Th>Measure</Th><Th right>Portfolio</Th><Th right>Benchmark</Th></tr></thead>
                <tbody>
                  {([['Total return', 'total_return', percent], ['Yearly return (CAGR)', 'cagr', percent], ['Volatility', 'volatility', percent], ['Sharpe ratio', 'sharpe', decimal], ['Largest fall', 'max_drawdown', percent], ['Money-weighted return', 'money_weighted_return', percent]] as const).map(([label, key, format]) => (
                    <Tr key={key}><Td>{label}</Td><Td right className="font-medium">{format(p.stats[key])}</Td><Td right>{format(p.benchmark_stats[key])}</Td></Tr>
                  ))}
                </tbody>
              </Table>
              <p className="px-4 py-3 text-[13px] text-muted">CAGR needs a full year of history. The money-weighted return also reflects when you added and withdrew money.</p>
            </Pane>
            <Pane title="Value and money invested" className="xl:col-span-6">
              <TimeChart label="Value and net money invested" format={(v) => money(v, 0)} axisFormat={(v) => compactMoney(v)} data={p.series.map((s) => ({ x: s.date, value: s.value, invested: s.invested }))}
                series={[{ key: 'value', label: 'Value', color: SERIES[0] }, { key: 'invested', label: 'Net invested', color: REFERENCE, dashed: true }]} />
            </Pane>
            <Pane title="Monthly returns" className="xl:col-span-6">
              <ColumnChart label="Monthly portfolio returns" signed xLabel="Month" xFormat={(m) => day(`${m}-01`, 'month')} format={(v) => percent(v, 1, true)} axisFormat={axisPercent}
                data={p.monthly.slice(-24).map((m) => ({ x: m.month, portfolio: m.portfolio }))} series={[{ key: 'portfolio', label: 'Portfolio', color: SERIES[0] }]} />
            </Pane>
          </div>
        </>
      )}
    </Loaded>
  )
}

function TransactionsTab({ id, onAdd }: { id: string; onAdd: () => void }) {
  const query = useTransactions(id)
  const [removing, setRemoving] = useState<Transaction | null>(null)
  const remove = useChange((t: Transaction) => api.delete(`/portfolios/${id}/transactions/${t.id}`), ['portfolios'])
  return (
    <div className="border border-line bg-panel">
      <Loaded query={query}>
        {(rows) => rows.length ? (
          <Table label="Transactions">
            <thead><tr><Th>Date</Th><Th>Type</Th><Th>Company</Th><Th right>Shares</Th><Th right>Price</Th><Th right>Fees</Th><Th right>Cash</Th><Th><span className="sr-only">Actions</span></Th></tr></thead>
            <tbody>
              {rows.map((t) => (
                <Tr key={t.id}>
                  <Td>{day(t.trade_date)}</Td><Td>{t.kind[0] + t.kind.slice(1).toLowerCase()}</Td><Td><TickerLink ticker={t.ticker} /></Td><Td right>{quantity(t.quantity)}</Td><Td right>{money(t.price)}</Td><Td right>{money(t.fees)}</Td>
                  <Td right className="font-medium">{signedMoney(t.kind === 'BUY' ? -(t.quantity * t.price + t.fees) : t.quantity * t.price - t.fees)}</Td>
                  <Td right><Button variant="ghost" size="icon" className="size-7" aria-label={`Delete ${t.kind.toLowerCase()} of ${t.ticker} on ${day(t.trade_date)}`} onClick={() => setRemoving(t)}><Trash2 /></Button></Td>
                </Tr>
              ))}
            </tbody>
          </Table>
        ) : <Empty title="No transactions yet" action={<Button onClick={onAdd}>Add transaction</Button>} />}
      </Loaded>
      <ConfirmDialog
        open={!!removing} onOpenChange={(o) => !o && setRemoving(null)} title="Delete this transaction?" action="Delete transaction" busy={remove.isPending}
        description={removing ? `${removing.kind[0] + removing.kind.slice(1).toLowerCase()} of ${quantity(removing.quantity)} ${removing.ticker} on ${day(removing.trade_date)}. Returns are worked out again without it.` : ''}
        onConfirm={() => removing && remove.mutate(removing, { onSuccess: () => toast.success('Transaction deleted'), onError: (e) => toast.error(e.message), onSettled: () => setRemoving(null) })}
      />
    </div>
  )
}

function CompareTab() {
  const query = useComparison(true)
  return (
    <Loaded query={query} height="h-96">
      {({ portfolios }) => {
        const shown = portfolios.slice(0, SERIES.length)
        const dates = [...new Set(shown.flatMap((p) => p.series.map((s) => s.date)))].sort()
        const lookup = shown.map((p) => new Map(p.series.map((s) => [s.date, s.return])))
        const data = dates.map((x) => Object.fromEntries([['x', x], ...shown.map((p, i) => [p.id, lookup[i].get(x) ?? null])]))
        return (
          <div className="panes">
            {shown.length < 2 && <Pane><p className="text-soft">Create a second portfolio with transactions to compare it here.</p></Pane>}
            {shown.length > 0 && <>
              <Pane title="Return since each portfolio’s first transaction" note="Portfolios that started on different dates faced different markets, so compare yearly figures as well.">
                <TimeChart label="Portfolio returns compared" zero data={data as never} format={(v) => percent(v, 1, true)} axisFormat={axisPercent} series={shown.map((p, i) => ({ key: p.id, label: p.name, color: SERIES[i] }))} />
              </Pane>
              <Pane flush>
                <Table label="Portfolio comparison">
                  <thead><tr><Th>Portfolio</Th><Th>Since</Th><Th right>Value</Th><Th right>Total return</Th><Th right>CAGR</Th><Th right>Volatility</Th><Th right>Sharpe</Th><Th right>Largest fall</Th></tr></thead>
                  <tbody>{portfolios.map((p) => <Tr key={p.id}><Td className="font-medium">{p.name}</Td><Td>{day(p.start)}</Td><Td right>{money(p.value, 0)}</Td><Td right className={tone(p.total_return)}>{percent(p.total_return, 1, true)}</Td><Td right>{percent(p.cagr)}</Td><Td right>{percent(p.volatility)}</Td><Td right>{decimal(p.sharpe)}</Td><Td right>{percent(p.max_drawdown)}</Td></Tr>)}</tbody>
                </Table>
              </Pane>
            </>}
          </div>
        )
      }}
    </Loaded>
  )
}

function PortfolioForm({ existing, onDone }: { existing?: Portfolio; onDone: (p: Portfolio) => void }) {
  const save = useChange((body: { name: string; description: string }) => existing ? api.put<Portfolio>(`/portfolios/${existing.id}`, body) : api.post<Portfolio>('/portfolios', body), ['portfolios'])
  const submit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const form = new FormData(e.currentTarget)
    save.mutate({ name: String(form.get('name')), description: String(form.get('description')) }, { onSuccess: onDone })
  }
  return (
    <form onSubmit={submit} className="grid gap-4">
      <Field id="pf-name" label="Name"><Input id="pf-name" name="name" required maxLength={80} defaultValue={existing?.name} /></Field>
      <Field id="pf-description" label="Description (optional)"><Input id="pf-description" name="description" maxLength={280} defaultValue={existing?.description} /></Field>
      {save.isError && <p role="alert" className="text-down">{save.error.message}</p>}
      <div className="flex justify-end"><Button type="submit" disabled={save.isPending}>{existing ? 'Save changes' : 'Create portfolio'}</Button></div>
    </form>
  )
}

export default function PortfolioPage() {
  const choice = useSelectedPortfolio()
  const [params, setParams] = useSearchParams()
  const [dialog, setDialog] = useState<'add' | 'create' | 'edit' | 'delete' | null>(params.get('add') ? 'add' : null)
  const tab = params.get('tab') ?? 'holdings'
  const summary = useSummary(choice.id)
  const remove = useChange((id: string) => api.delete(`/portfolios/${id}`), ['portfolios'])
  const closeDialog = () => { setDialog(null); if (params.has('add')) setParams({}, { replace: true }) }
  const s = summary.data
  return (
    <>
      <PageHeader
        title="Portfolio" description={choice.selected?.description || undefined}
        actions={<>
          <PortfolioPicker choice={choice} />
          {choice.selected && <Button variant="outline" size="icon" aria-label="Rename or delete portfolio" onClick={() => setDialog('edit')}><MoreHorizontal /></Button>}
          <Button variant="outline" onClick={() => setDialog('create')}>New portfolio</Button>
          {choice.selected && <Button onClick={() => setDialog('add')}><Plus />Add transaction</Button>}
        </>}
      />
      <WithPortfolio choice={choice} empty={<div className="border border-line bg-panel"><Empty title="No portfolio yet" action={<Button onClick={() => setDialog('create')}>Create portfolio</Button>}>A portfolio groups the companies you want to track together.</Empty></div>}>
        {(id) => (
          <>
            {s && <Warnings items={s.warnings} />}
            <div className="panes grid-cols-2 lg:grid-cols-4">
              {([['Value', money(s?.value), s && `Cost ${money(s.cost_basis, 0)}`, undefined], ['Last session', signedMoney(s?.day_change), percent(s?.day_change_pct, 2, true), s?.day_change], ['Unrealised gain', signedMoney(s?.unrealised), percent(s?.unrealised_pct, 1, true), s?.unrealised], ['Realised gain', signedMoney(s?.realised), s && `Dividends ${money(s.dividends, 0)}, fees ${money(s.fees, 0)}`, s?.realised]] as const).map(([label, value, note, sign]) => (
                <div key={label} className="num px-4 py-3"><p className="text-soft">{label}</p><p className={cn('text-xl font-semibold', sign !== undefined && tone(sign))}>{value}</p><p className="text-[13px] text-muted">{note}</p></div>
              ))}
            </div>
            <Tabs value={tab} onValueChange={(t) => setParams(t === 'holdings' ? {} : { tab: t }, { replace: true })} className="mt-5">
              <TabsList aria-label="Portfolio sections"><TabsTrigger value="holdings">Holdings</TabsTrigger><TabsTrigger value="performance">Performance</TabsTrigger><TabsTrigger value="transactions">Transactions</TabsTrigger><TabsTrigger value="compare">Compare portfolios</TabsTrigger></TabsList>
              <TabsContent value="holdings" className="mt-4"><div className="border border-line bg-panel"><Loaded query={summary}>{(x) => <Holdings summary={x} onAdd={() => setDialog('add')} />}</Loaded></div></TabsContent>
              <TabsContent value="performance" className="mt-4"><PerformanceTab id={id} /></TabsContent>
              <TabsContent value="transactions" className="mt-4"><TransactionsTab id={id} onAdd={() => setDialog('add')} /></TabsContent>
              <TabsContent value="compare" className="mt-4"><CompareTab /></TabsContent>
            </Tabs>
            {s && <SourceNote meta={s.meta}>Gains use the average-cost method and include fees.</SourceNote>}
          </>
        )}
      </WithPortfolio>

      {choice.selected && <TransactionDialog open={dialog === 'add'} onOpenChange={(o) => !o && closeDialog()} portfolioId={choice.id} portfolioName={choice.selected.name} />}
      <Dialog open={dialog === 'create'} onOpenChange={(o) => !o && closeDialog()} title="New portfolio"><PortfolioForm onDone={(p) => { choice.select(p.id); closeDialog(); toast.success('Portfolio created') }} /></Dialog>
      <Dialog open={dialog === 'edit'} onOpenChange={(o) => !o && closeDialog()} title="Portfolio details">
        <PortfolioForm existing={choice.selected} onDone={() => { closeDialog(); toast.success('Changes saved') }} />
        <Rows className="mt-5 border-t border-line"><Row label="Remove this portfolio and its transactions"><Button variant="danger" size="sm" onClick={() => setDialog('delete')}>Delete portfolio</Button></Row></Rows>
      </Dialog>
      <ConfirmDialog open={dialog === 'delete'} onOpenChange={(o) => !o && closeDialog()} title={`Delete ${choice.selected?.name}?`} description="All of its transactions are deleted too. This cannot be undone." action="Delete portfolio" busy={remove.isPending}
        onConfirm={() => remove.mutate(choice.id, { onSuccess: () => { closeDialog(); toast.success('Portfolio deleted') }, onError: (e) => toast.error(e.message) })} />
    </>
  )
}
