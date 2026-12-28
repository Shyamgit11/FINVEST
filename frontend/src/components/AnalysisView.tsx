import { CheckCircle2, TriangleAlert } from 'lucide-react'
import { useId, useState } from 'react'
import { Link } from 'react-router-dom'
import type { Analysis, Evidence } from '@/types/api'
import { cn } from '@/utils/cn'
import { ClaimLegend, ClaimMark } from './ClaimMark'
import { Tooltip } from './ui/tooltip'

function EvidenceDetail({ e }: { e: Evidence }) {
  return (
    <div className="grid gap-1">
      <p className="font-medium">{e.label}{e.page && `, page ${e.page}`}</p>
      <p className={cn('num', e.kind === 'document' && 'line-clamp-6 text-soft')}>{e.display}</p>
      {e.formula && <p className="text-soft">{e.formula}</p>}
      <p className="text-muted">{[e.period, e.kind !== 'document' && e.source].filter(Boolean).join('. ')}</p>
    </div>
  )
}

/** A structured answer: each claim carries its kind and opens its sources. */
export function AnalysisView({ analysis, hideSummary }: { analysis: Analysis; hideSummary?: boolean }) {
  const prefix = useId()
  const [active, setActive] = useState<string | null>(null)
  const byId = new Map(analysis.evidence.map((e) => [e.id, e]))
  const { verification: v } = analysis
  const show = (id: string) => {
    setActive(id)
    requestAnimationFrame(() => document.getElementById(prefix + id)?.scrollIntoView({ block: 'nearest', behavior: 'smooth' }))
  }
  return (
    <div>
      {!hideSummary && <p className="max-w-3xl text-[15px] leading-relaxed">{analysis.summary}</p>}
      {!analysis.summary_verified && <p className="mt-2 flex gap-2 text-warn"><TriangleAlert className="mt-0.5 size-4 shrink-0" />A figure in this summary does not match any source. Rely on the checked points below.</p>}
      {analysis.sections.length > 0 && <ClaimLegend className="mt-4" kinds={v.unverified ? ['fact', 'calculation', 'interpretation', 'unverified'] : undefined} />}
      {analysis.sections.map((s) => (
        <section key={s.heading} className="mt-5">
          <h3 className="font-semibold">{s.heading}</h3>
          <ul className="mt-1.5 grid max-w-3xl gap-2">
            {s.claims.map((c, i) => (
              <li key={i} className="grid grid-cols-[auto_1fr] gap-x-3">
                <ClaimMark kind={c.kind} className="mt-[5px]" />
                <div>
                  <span className={c.kind === 'unverified' ? 'text-muted' : undefined}>{c.text}</span>
                  {c.evidence.map((id) => byId.has(id) && (
                    <Tooltip key={id} content={<EvidenceDetail e={byId.get(id)!} />}>
                      <button type="button" onClick={() => show(id)} aria-label={`Source ${id}: ${byId.get(id)!.label}`} className="num ml-1.5 rounded-sm border border-edge px-1 text-xs text-link hover:bg-raised">{id}</button>
                    </Tooltip>
                  ))}
                  {c.issue && <p className="text-[13px] text-warn">{c.issue}</p>}
                </div>
              </li>
            ))}
          </ul>
        </section>
      ))}
      {analysis.limitations.length > 0 && <ul className="mt-5 grid max-w-3xl gap-1 text-[13px] text-muted">{analysis.limitations.map((l) => <li key={l}>{l}</li>)}</ul>}
      {analysis.evidence.length > 0 && (
        <details className="group mt-4 max-w-3xl border-y border-line" open={active ? true : undefined}>
          <summary className="flex cursor-pointer items-center gap-2 py-2.5 text-soft hover:text-ink">
            {v.unverified ? <TriangleAlert className="size-4 text-warn" /> : <CheckCircle2 className="size-4 text-up" />}
            {v.verified} of {v.claims} claims match their sources. Show {analysis.evidence.length} {analysis.evidence.length === 1 ? 'source' : 'sources'}
          </summary>
          <ol className="divide-y divide-line/70 pb-2">
            {analysis.evidence.map((e) => (
              <li key={e.id} id={prefix + e.id} className={cn('grid grid-cols-[2.5rem_1fr] px-2 py-2 text-[13px]', active === e.id && 'bg-raised')}>
                <span className="num text-muted">{e.id}</span>
                <EvidenceDetail e={e} />
              </li>
            ))}
          </ol>
        </details>
      )}
      <p className="mt-3 text-[13px] text-muted">
        {analysis.engine}. {analysis.data_mode === 'demo' && 'Figures are simulated. '}{analysis.disclaimer}
        {analysis.tickers.map((t) => <Link key={t} to={`/companies/${encodeURIComponent(t)}`} className="ml-2 text-link hover:underline">{t}</Link>)}
      </p>
    </div>
  )
}
