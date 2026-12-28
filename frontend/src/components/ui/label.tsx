import * as LabelPrimitive from '@radix-ui/react-label'
import type { ComponentProps, ReactNode } from 'react'
import { cn } from '@/utils/cn'

export function Label({ className, ...props }: ComponentProps<typeof LabelPrimitive.Root>) {
  return <LabelPrimitive.Root className={cn('text-[13px] text-soft', className)} {...props} />
}

/** Label, control and hint or error in one block. */
export function Field({ id, label, hint, error, children, className }: {
  id: string; label: string; hint?: ReactNode; error?: string; children: ReactNode; className?: string
}) {
  return (
    <div className={cn('grid content-start gap-1.5', className)}>
      <Label htmlFor={id}>{label}</Label>
      {children}
      {error ? <p role="alert" className="text-[13px] text-down">{error}</p> : hint ? <p className="text-[13px] text-muted">{hint}</p> : null}
    </div>
  )
}
