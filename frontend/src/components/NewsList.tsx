import { ExternalLink } from 'lucide-react'
import { Link } from 'react-router-dom'
import type { NewsItem } from '@/types/api'
import { moment } from '@/utils/format'

export function NewsList({ items, summaries, limit }: { items: NewsItem[]; summaries?: boolean; limit?: number }) {
  if (!items.length) return <p className="text-soft">No recent news.</p>
  return (
    <ul className="divide-y divide-line/70">
      {items.slice(0, limit).map((n) => {
        const ticker = n.tickers[0]
        return (
          <li key={n.published_at + n.headline} className="py-2.5 first:pt-0">
            {n.url
              ? <a href={n.url} target="_blank" rel="noreferrer noopener" className="font-medium hover:underline">{n.headline} <ExternalLink className="inline size-3.5 text-muted" aria-label="Opens the source" /></a>
              : ticker ? <Link to={`/companies/${encodeURIComponent(ticker)}`} className="font-medium hover:underline">{n.headline}</Link> : <span className="font-medium">{n.headline}</span>}
            {summaries && <p className="mt-0.5 text-soft">{n.summary}</p>}
            <p className="mt-0.5 text-[13px] text-muted">{moment(n.published_at)}, {n.source}{n.simulated && ' (simulated)'}</p>
          </li>
        )
      })}
    </ul>
  )
}
