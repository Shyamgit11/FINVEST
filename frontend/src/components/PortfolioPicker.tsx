import type { ReactNode } from 'react'
import { Select } from '@/components/ui/select'
import type { useSelectedPortfolio } from '@/hooks/queries'
import { ErrorNote, Loaded } from './common'

export function PortfolioPicker({ choice, className = 'w-52' }: { choice: ReturnType<typeof useSelectedPortfolio>; className?: string }) {
  if (!choice.selected) return null
  return <Select label="Portfolio" className={className} value={choice.id} onChange={choice.select} options={choice.list.map((p) => ({ value: p.id, label: p.name }))} />
}

/** Waits for the portfolio list, then renders with a selected id or the given empty state. */
export function WithPortfolio({ choice, empty, children }: { choice: ReturnType<typeof useSelectedPortfolio>; empty: ReactNode; children: (id: string) => ReactNode }) {
  if (choice.query.isError) return <ErrorNote error={choice.query.error} onRetry={() => choice.query.refetch()} />
  return <Loaded query={choice.query} height="h-96">{() => (choice.id ? children(choice.id) : empty)}</Loaded>
}
