import { cn } from '@/utils/cn'
import type { ClaimKind } from '@/types/api'

const CLAIM_KINDS: Record<ClaimKind, { label: string; hint: string }> = {
  fact: { label: 'Reported fact', hint: 'Taken from a statement or a document.' },
  calculation: { label: 'Calculated', hint: 'Computed by FINVEST from reported figures.' },
  interpretation: { label: 'Interpretation', hint: 'A reading of the figures. Judge it for yourself.' },
  unverified: { label: 'Not verified', hint: 'Failed the source check. Do not rely on it.' },
}

/** Shape as well as colour tells the kinds of claim apart. */
export function ClaimMark({ kind, className }: { kind: ClaimKind; className?: string }) {
  return (
    <svg viewBox="0 0 12 12" className={cn('size-3 shrink-0', className)} role="img" aria-label={CLAIM_KINDS[kind].label}>
      {kind === 'fact' && <rect x="1.5" y="1.5" width="9" height="9" fill="#338ced" />}
      {kind === 'calculation' && <><circle cx="6" cy="6" r="4.75" fill="none" stroke="#00a888" strokeWidth="1.8" /><circle cx="6" cy="6" r="1.7" fill="#00a888" /></>}
      {kind === 'interpretation' && <path d="M6 1 11 6 6 11 1 6Z" fill="none" stroke="#9887ef" strokeWidth="1.6" />}
      {kind === 'unverified' && <path d="M2 2 10 10M10 2 2 10" stroke="#e0a83a" strokeWidth="2" strokeLinecap="round" />}
    </svg>
  )
}

export function ClaimLegend({ kinds = ['fact', 'calculation', 'interpretation'] as ClaimKind[], className }: { kinds?: ClaimKind[]; className?: string }) {
  return (
    <ul className={cn('flex flex-wrap gap-x-5 gap-y-1 text-[13px] text-muted', className)}>
      {kinds.map((k) => <li key={k} className="flex items-center gap-2"><ClaimMark kind={k} />{CLAIM_KINDS[k].label}</li>)}
    </ul>
  )
}
