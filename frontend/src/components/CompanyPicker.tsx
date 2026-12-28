import { Command } from 'cmdk'
import { useId, useState } from 'react'
import { useDebounced, useSymbolSearch } from '@/hooks/queries'
import { fieldClass } from './ui/input'
import { TickerText } from './common'
import { cn } from '@/utils/cn'

/** A search box that ends in one chosen ticker. */
export function CompanyPicker({ id, value, onChange, placeholder = 'Search by name or ticker', className, label = 'Company' }: {
  id?: string; value: string; onChange: (ticker: string) => void; placeholder?: string; className?: string; label?: string
}) {
  const fallback = useId()
  const [text, setText] = useState('')
  const [open, setOpen] = useState(false)
  const settled = useDebounced(text, 150)
  const search = useSymbolSearch(open ? settled : '')
  return (
    <Command shouldFilter={false} label={label} className={cn('relative', className)}
      onKeyDown={(e) => { if (e.key === 'Escape' && open) { e.stopPropagation(); setOpen(false) } }}>
      <Command.Input
        id={id ?? fallback} aria-label={label} className={fieldClass} placeholder={placeholder}
        value={open ? text : value} onValueChange={(v) => { setText(v); setOpen(true) }}
        onFocus={() => { setText(''); setOpen(true) }} onBlur={() => setOpen(false)}
      />
      {open && text.trim() && (
        <Command.List className="absolute z-40 mt-1 max-h-64 w-full min-w-64 overflow-y-auto rounded-md border border-edge bg-raised p-1 shadow-xl shadow-black/40" onMouseDown={(e) => e.preventDefault()}>
          {(search.data ?? []).map((m) => (
            <Command.Item key={m.ticker} value={m.ticker} onSelect={() => { onChange(m.ticker); setOpen(false); setText('') }} className="cursor-pointer truncate rounded-sm px-2.5 py-1.5 data-[selected=true]:bg-line">
              <TickerText ticker={m.ticker} /> <span className="ml-1 text-soft">{m.name}</span>
            </Command.Item>
          ))}
          {!search.data?.length && <p className="px-2.5 py-2 text-[13px] text-muted">{search.isError ? search.error.message : search.isFetching || settled !== text ? 'Searching' : 'No company matches.'}</p>}
        </Command.List>
      )}
    </Command>
  )
}
