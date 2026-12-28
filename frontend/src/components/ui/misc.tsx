import type { ReactNode } from 'react'
import { cn } from '@/utils/cn'

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden className={cn('animate-pulse rounded-sm bg-raised', className)} />
}

export function Badge({ children, tone = 'neutral', className }: { children: ReactNode; tone?: 'neutral' | 'warn' | 'up' | 'down'; className?: string }) {
  const tones = { neutral: 'border-edge text-soft', warn: 'border-warn/50 text-warn', up: 'border-up/50 text-up', down: 'border-down/50 text-down' }
  return <span className={cn('inline-flex items-center gap-1.5 rounded-sm border px-1.5 py-px text-xs whitespace-nowrap', tones[tone], className)}>{children}</span>
}

export function Checkbox({ checked, onChange, children }: { checked: boolean; onChange: (checked: boolean) => void; children: ReactNode }) {
  return (
    <label className="flex cursor-pointer items-center gap-2.5 py-1 text-[13px] text-soft hover:text-ink">
      <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} className="size-4 accent-(--color-accent)" />
      {children}
    </label>
  )
}
