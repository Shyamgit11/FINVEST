import { ArrowDown, ArrowUp } from 'lucide-react'
import type { ComponentProps, ReactNode } from 'react'
import { cn } from '@/utils/cn'

export function Table({ className, label, ...props }: ComponentProps<'table'> & { label: string }) {
  return (
    <div className="relative overflow-x-auto" tabIndex={0} role="region" aria-label={label}>
      <table className={cn('num w-full border-collapse text-[13px]', className)} {...props} />
    </div>
  )
}
export function Th({ className, right, ...props }: ComponentProps<'th'> & { right?: boolean }) {
  return <th scope="col" className={cn('border-b border-line px-3 py-2 text-left font-medium whitespace-nowrap text-muted first:pl-4 last:pr-4', right && 'text-right', className)} {...props} />
}
export function Td({ className, right, ...props }: ComponentProps<'td'> & { right?: boolean }) {
  return <td className={cn('border-b border-line/60 px-3 py-2 whitespace-nowrap first:pl-4 last:pr-4', right && 'text-right', className)} {...props} />
}
export function Tr({ className, ...props }: ComponentProps<'tr'>) {
  return <tr className={cn('hover:bg-raised/60 [&:last-child>td]:border-b-0', className)} {...props} />
}

export function SortableTh<K extends string>({ column, sort, descending, onSort, right, children }: {
  column: K; sort: K; descending: boolean; onSort: (column: K) => void; right?: boolean; children: ReactNode
}) {
  const active = column === sort
  const Icon = descending ? ArrowDown : ArrowUp
  return (
    <Th right={right} aria-sort={active ? (descending ? 'descending' : 'ascending') : 'none'}>
      <button type="button" onClick={() => onSort(column)} className={cn('inline-flex items-center gap-1 hover:text-ink', active && 'text-ink', right && 'flex-row-reverse')}>
        {children}<Icon className={cn('size-3', !active && 'opacity-0')} aria-hidden />
      </button>
    </Th>
  )
}
