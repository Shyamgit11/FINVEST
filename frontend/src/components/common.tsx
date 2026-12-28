/** Building blocks shared by every page. */
import type { UseQueryResult } from '@tanstack/react-query'
import { Star } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/misc'
import { Tooltip } from '@/components/ui/tooltip'
import { useSetWatched, useWatchlist } from '@/hooks/queries'
import type { DataMeta, Metric } from '@/types/api'
import { cn } from '@/utils/cn'
import { byUnit, day } from '@/utils/format'

export function PageHeader({ title, description, actions }: { title: ReactNode; description?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="mb-5 flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight [font-stretch:108%]">{title}</h1>
        {description && <p className="mt-1 max-w-2xl text-soft">{description}</p>}
      </div>
      {actions && <div className="no-print flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  )
}

export function Pane({ title, note, actions, children, className, flush }: {
  title?: ReactNode; note?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string
  /** Lets tables run to the pane's edges. */
  flush?: boolean
}) {
  return (
    <section className={cn('flex flex-col bg-panel', className)}>
      {(title || actions) && (
        <div className="flex min-h-12 flex-wrap items-start justify-between gap-x-4 gap-y-2 px-4 pt-3 pb-2">
          <div className="min-w-0">
            <h2 className="font-semibold">{title}</h2>
            {note && <p className="text-[13px] text-muted">{note}</p>}
          </div>
          {actions}
        </div>
      )}
      <div className={cn('min-w-0 flex-1', !flush && 'px-4 pb-4', !flush && !title && !actions && 'pt-4')}>{children}</div>
    </section>
  )
}

/** Renders loading, error and success for a query, so that no pane is ever silently blank. */
export function Loaded<T>({ query, children, height = 'h-40', className }: {
  query: UseQueryResult<T>; children: (data: T) => ReactNode; height?: string; className?: string
}) {
  if (query.data !== undefined) return <>{children(query.data)}</>
  if (query.isError) return <ErrorNote error={query.error} onRetry={() => query.refetch()} className={className} />
  return <div role="status" aria-label="Loading" className={cn('p-4', className)}><Skeleton className={cn('w-full', height)} /></div>
}

export function ErrorNote({ error, onRetry, className }: { error: Error; onRetry?: () => void; className?: string }) {
  return (
    <div role="alert" className={cn('p-4', className)}>
      <p className="text-soft">{error.message}</p>
      {onRetry && <Button variant="outline" size="sm" className="mt-3" onClick={onRetry}>Try again</Button>}
    </div>
  )
}

export function Empty({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="px-4 py-8">
      <p className="font-medium">{title}</p>
      {children && <p className="mt-1 max-w-md text-soft">{children}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

export function Warnings({ items }: { items: string[] }) {
  if (!items.length) return null
  return (
    <ul className="mb-4 grid gap-1 border-l-2 border-warn bg-panel px-4 py-2.5 text-soft">
      {items.map((w) => <li key={w}>{w}</li>)}
    </ul>
  )
}

/** The .SIM ending marks a simulated security. It stays visible but steps back. */
export function TickerText({ ticker }: { ticker: string }) {
  const simulated = ticker.endsWith('.SIM')
  return <span className="font-semibold">{simulated ? ticker.slice(0, -4) : ticker}{simulated && <span className="font-normal text-muted">.SIM</span>}</span>
}

export function TickerLink({ ticker, name }: { ticker: string; name?: string }) {
  return (
    <Link to={`/companies/${encodeURIComponent(ticker)}`} className="group inline-block min-w-0 max-w-full">
      <span className="group-hover:underline"><TickerText ticker={ticker} /></span>
      {name && <span className="block truncate text-[13px] text-muted">{name}</span>}
    </Link>
  )
}

export function SourceNote({ meta, children }: { meta: DataMeta; children?: ReactNode }) {
  return (
    <p className="mt-5 max-w-4xl text-[13px] text-muted">
      {meta.label}{meta.as_of ? ` as of ${day(meta.as_of)}` : ''}. Source: {meta.provider}. {meta.note} {children}
    </p>
  )
}

/** A metric with its explanation, formula and inputs one hover, focus or tap away. */
export function MetricValue({ metric, currency, className }: { metric: Metric; currency?: string; className?: string }) {
  return (
    <Tooltip
      content={
        <div className="grid gap-2">
          <p>{metric.explanation}</p>
          <div className="num border-t border-edge pt-2 text-soft">
            <p>{metric.formula}</p>
            {metric.kind === 'calculated' && metric.inputs.map((i) => (
              <p key={i.label} className="flex justify-between gap-4"><span>{i.label}</span><span className="text-ink">{byUnit(i.value, i.unit, currency)}</span></p>
            ))}
            <p className="mt-1">Period: {metric.period}</p>
          </div>
          {metric.reason && <p className="text-warn">{metric.reason}</p>}
        </div>
      }
    >
      <button type="button" className={cn('num cursor-help underline decoration-edge decoration-dotted underline-offset-4', className)}>
        {metric.value === null ? <span className="text-muted">{metric.reason?.startsWith('Not meaningful') ? 'n/m' : 'n/a'}</span> : byUnit(metric.value, metric.unit, currency)}
      </button>
    </Tooltip>
  )
}

export function WatchButton({ ticker, compact }: { ticker: string; compact?: boolean }) {
  const list = useWatchlist()
  const change = useSetWatched()
  const watched = !!list.data?.some((r) => r.ticker === ticker)
  const text = watched ? 'Remove from watchlist' : 'Add to watchlist'
  return (
    <Button
      variant={compact ? 'ghost' : 'outline'} size={compact ? 'icon' : 'default'} aria-label={compact ? `${text}: ${ticker}` : undefined}
      aria-pressed={watched} disabled={list.isPending || change.isPending} className={compact ? 'size-7' : undefined}
      onClick={() => change.mutate({ ticker, watched: !watched }, {
        onSuccess: () => toast.success(watched ? `${ticker} removed from your watchlist` : `${ticker} added to your watchlist`),
        onError: (e) => toast.error(e.message),
      })}
    >
      <Star className={watched ? 'fill-warn text-warn' : ''} />{!compact && text}
    </Button>
  )
}

/** Label and value rows with a hairline between them. */
export function Rows({ children, className }: { children: ReactNode; className?: string }) {
  return <dl className={cn('divide-y divide-line/70', className)}>{children}</dl>
}
export function Row({ label, children, sub }: { label: ReactNode; children: ReactNode; sub?: ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-4 py-2">
      <dt className="text-soft">{label}</dt>
      <dd className="num text-right font-medium">{children}{sub && <span className="block text-[13px] font-normal text-muted">{sub}</span>}</dd>
    </div>
  )
}
