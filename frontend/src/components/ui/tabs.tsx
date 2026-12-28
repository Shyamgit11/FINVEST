import * as TabsPrimitive from '@radix-ui/react-tabs'
import type { ComponentProps } from 'react'
import { cn } from '@/utils/cn'

export const Tabs = TabsPrimitive.Root
export const TabsContent = TabsPrimitive.Content

export function TabsList({ className, ...props }: ComponentProps<typeof TabsPrimitive.List>) {
  return <TabsPrimitive.List className={cn('flex gap-6 overflow-x-auto border-b border-line', className)} {...props} />
}
export function TabsTrigger({ className, ...props }: ComponentProps<typeof TabsPrimitive.Trigger>) {
  return (
    <TabsPrimitive.Trigger
      className={cn('-mb-px border-b-2 border-transparent py-2.5 whitespace-nowrap text-soft transition-colors hover:text-ink focus-visible:outline-offset-[-2px] data-[state=active]:border-ink data-[state=active]:font-medium data-[state=active]:text-ink', className)}
      {...props}
    />
  )
}

/** A compact choice between a few values, such as a chart range. */
export function Segmented<T extends string>({ value, onChange, options, label }: {
  value: T; onChange: (value: T) => void; options: { value: T; label: string }[]; label: string
}) {
  return (
    <div role="group" aria-label={label} className="inline-flex justify-self-start rounded-md border border-edge">
      {options.map((o) => (
        <button
          key={o.value} type="button" aria-pressed={o.value === value} onClick={() => onChange(o.value)}
          className={cn('h-8 px-2.5 text-[13px] transition-colors first:rounded-l-sm last:rounded-r-sm', o.value === value ? 'bg-line font-medium text-ink' : 'text-muted hover:text-ink')}
        >{o.label}</button>
      ))}
    </div>
  )
}
