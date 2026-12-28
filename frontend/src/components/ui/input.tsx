import type { ComponentProps } from 'react'
import { cn } from '@/utils/cn'

export const fieldClass =
  'h-9 w-full rounded-md border border-edge bg-page px-3 text-ink transition-colors hover:border-muted focus-visible:border-link focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-link disabled:opacity-50 aria-invalid:border-down'

export function Input({ className, ...props }: ComponentProps<'input'>) {
  return <input className={cn(fieldClass, className)} {...props} />
}
