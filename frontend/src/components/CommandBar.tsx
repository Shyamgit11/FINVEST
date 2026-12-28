/** Search with terminal-style shortcuts: "HLDN RISK" or "HLDN FS" jumps straight to a view. */
import { Command } from 'cmdk'
import * as DialogPrimitive from '@radix-ui/react-dialog'
import { Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { NAVIGATION } from '@/layouts/navigation'
import { useDebounced, useSymbolSearch } from '@/hooks/queries'
import { parseCommand, VIEWS } from '@/utils/commands'
import { TickerText } from './common'

const itemClass = 'flex cursor-pointer items-center justify-between gap-4 rounded-sm px-3 py-2 data-[selected=true]:bg-line'

export function CommandBar() {
  const [open, setOpen] = useState(false)
  const [input, setInput] = useState('')
  const navigate = useNavigate()
  const { term, view } = parseCommand(input)
  const settled = useDebounced(term, 150)
  const search = useSymbolSearch(settled)

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const typing = e.target instanceof HTMLElement && (e.target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName))
      if ((e.key === 'k' && (e.metaKey || e.ctrlKey)) || (e.key === '/' && !typing)) {
        e.preventDefault()
        setOpen(true)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const go = (to: string) => { setOpen(false); setInput(''); navigate(to) }
  const matches = term ? (search.data ?? []) : []
  const pages = NAVIGATION.filter((n) => !view && n.label.toLowerCase().includes(term.toLowerCase()))
  const viewsFor = () => (view ? [view] : matches.length === 1 ? VIEWS : VIEWS.slice(0, 1))

  return (
    <DialogPrimitive.Root open={open} onOpenChange={setOpen}>
      <DialogPrimitive.Trigger className="flex h-9 min-w-0 max-w-md flex-1 items-center gap-2.5 rounded-md border border-edge bg-page px-3 text-left text-muted transition-colors hover:border-muted">
        <Search className="size-4 shrink-0" />
        <span className="flex-1 truncate">Search companies and pages</span>
        <kbd className="hidden font-sans text-xs sm:inline">Ctrl K</kbd>
      </DialogPrimitive.Trigger>
      <DialogPrimitive.Portal>
        <DialogPrimitive.Overlay className="fixed inset-0 z-40 bg-black/60" />
        <DialogPrimitive.Content aria-describedby={undefined} className="fixed top-[12vh] left-1/2 z-50 w-[calc(100vw-2rem)] max-w-xl -translate-x-1/2 overflow-hidden rounded-lg border border-edge bg-panel shadow-2xl shadow-black/60 focus:outline-none">
          <DialogPrimitive.Title className="sr-only">Search</DialogPrimitive.Title>
          <Command shouldFilter={false} label="Search companies and pages">
            <div className="flex items-center gap-3 border-b border-line px-4">
              <Search className="size-4 text-muted" />
              <Command.Input value={input} onValueChange={setInput} placeholder="Company, ticker or page" className="h-12 w-full bg-transparent text-base outline-none" />
            </div>
            <Command.List className="max-h-[50vh] overflow-y-auto p-2">
              {matches.length > 0 && (
                <Command.Group heading="Companies" className="[&_[cmdk-group-heading]]:px-3 [&_[cmdk-group-heading]]:py-1.5 [&_[cmdk-group-heading]]:text-[13px] [&_[cmdk-group-heading]]:text-muted">
                  {matches.flatMap((m) => viewsFor().map((v) => (
                    <Command.Item key={m.ticker + v.code} value={m.ticker + v.code} onSelect={() => go(v.to(encodeURIComponent(m.ticker)))} className={itemClass}>
                      <span className="min-w-0 truncate"><TickerText ticker={m.ticker} /> <span className="ml-2 text-soft">{m.name}</span></span>
                      <span className="shrink-0 text-[13px] text-muted">{v.label}</span>
                    </Command.Item>
                  )))}
                </Command.Group>
              )}
              {pages.length > 0 && (
                <Command.Group heading="Pages" className="[&_[cmdk-group-heading]]:px-3 [&_[cmdk-group-heading]]:py-1.5 [&_[cmdk-group-heading]]:text-[13px] [&_[cmdk-group-heading]]:text-muted">
                  {pages.map((p) => (
                    <Command.Item key={p.to} value={p.to} onSelect={() => go(p.to)} className={itemClass}>
                      <span className="flex items-center gap-3"><p.icon className="size-4 text-muted" />{p.label}</span>
                    </Command.Item>
                  ))}
                </Command.Group>
              )}
              {!matches.length && !pages.length && (
                <p className="px-3 py-6 text-soft">{search.isError ? search.error.message : search.isFetching || settled !== term ? 'Searching' : `Nothing matches “${term}”.`}</p>
              )}
            </Command.List>
            <p className="border-t border-line px-4 py-2 text-[13px] text-muted">
              Add a code after a ticker: {VIEWS.map((v, i) => <span key={v.code}>{i > 0 && ', '}<span className="text-soft">{v.code}</span> {v.hint}</span>)}
            </p>
          </Command>
        </DialogPrimitive.Content>
      </DialogPrimitive.Portal>
    </DialogPrimitive.Root>
  )
}
