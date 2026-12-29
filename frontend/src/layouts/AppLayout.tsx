import * as DialogPrimitive from '@radix-ui/react-dialog'
import { LogOut, Menu, PanelLeftClose, PanelLeftOpen, X } from 'lucide-react'
import { Suspense, useEffect, useState } from 'react'
import { Link, Outlet, useLocation } from 'react-router-dom'
import { CommandBar } from '@/components/CommandBar'
import { ErrorBoundary } from '@/components/ErrorBoundary'
import { Button } from '@/components/ui/button'
import { Badge, Skeleton } from '@/components/ui/misc'
import { Tooltip } from '@/components/ui/tooltip'
import { useAuth } from '@/hooks/useAuth'
import { useStatus } from '@/hooks/queries'
import { cn } from '@/utils/cn'
import { day } from '@/utils/format'
import { NAVIGATION } from './navigation'

const IS_DEMO = import.meta.env.MODE === 'demo'
const COLLAPSED_KEY = 'finvest.sidebar'

export function Logo({ compact }: { compact?: boolean }) {
  return (
    <span className="flex items-center gap-2.5">
      <img src={`${import.meta.env.BASE_URL}favicon.svg`} alt="" className="size-7" />
      <span className={cn('text-[15px] font-bold whitespace-nowrap [font-stretch:115%]', compact && 'sr-only')}>FINVEST AI</span>
    </span>
  )
}

function Navigation({ collapsed, onNavigate }: { collapsed?: boolean; onNavigate?: () => void }) {
  const { pathname } = useLocation()
  return (
    <nav aria-label="Main" className="grid gap-0.5 px-2">
      {NAVIGATION.map((n) => {
        const active = n.to === '/' ? pathname === '/' : pathname.startsWith(n.to) || (!!n.also && pathname.startsWith(n.also))
        const link = (
          <Link
            to={n.to} onClick={onNavigate} aria-current={active ? 'page' : undefined}
            className={cn('flex h-9 items-center gap-3 rounded-md px-3 transition-colors', active ? 'bg-raised font-medium text-ink' : 'text-soft hover:bg-raised/60 hover:text-ink', collapsed && 'justify-center px-0')}
          >
            <n.icon className={cn('size-[18px] shrink-0', active ? 'text-link' : 'text-muted')} strokeWidth={1.75} />
            <span className={collapsed ? 'sr-only' : 'truncate'}>{n.label}</span>
          </Link>
        )
        return collapsed ? <Tooltip key={n.to} content={n.label} side="right">{link}</Tooltip> : <div key={n.to}>{link}</div>
      })}
    </nav>
  )
}

function DataBadge() {
  const { data } = useStatus()
  if (!data) return null
  return (
    <Tooltip content={<><p>{data.data.note}</p><p className="mt-1 text-soft">Provider: {data.data.provider}</p></>} side="bottom">
      <Link to="/settings#data">
        <Badge tone={data.data.mode === 'demo' ? 'warn' : 'neutral'} className="px-2 py-1">
          <span className="sm:hidden">{data.data.mode === 'demo' ? 'Demo' : 'Live'}</span><span className="hidden sm:inline">{data.data.label}</span>{data.data.as_of && <span className="hidden text-soft lg:inline">{day(data.data.as_of)}</span>}
        </Badge>
      </Link>
    </Tooltip>
  )
}

export function AppLayout() {
  const { user, signOut } = useAuth()
  const { pathname } = useLocation()
  const [collapsed, setCollapsed] = useState(() => { try { return localStorage.getItem(COLLAPSED_KEY) === '1' } catch { return false } })
  const [drawer, setDrawer] = useState(false)

  useEffect(() => { window.scrollTo(0, 0) }, [pathname])

  const toggle = () => {
    setCollapsed(!collapsed)
    try { localStorage.setItem(COLLAPSED_KEY, collapsed ? '0' : '1') } catch { /* storage may be blocked */ }
  }

  return (
    <div className="flex min-h-dvh">
      <a href="#main" className="sr-only z-50 rounded-md bg-ink px-3 py-2 text-page focus:not-sr-only focus:fixed focus:top-2 focus:left-2">Skip to content</a>
      <aside className={cn('no-print sticky top-0 hidden h-dvh shrink-0 flex-col border-r border-line bg-panel md:flex', collapsed ? 'w-16' : 'w-56')}>
        <Link to="/" className={cn('flex h-14 items-center', collapsed ? 'justify-center' : 'px-4')}><Logo compact={collapsed} /></Link>
        <div className="mt-2 flex-1 overflow-y-auto"><Navigation collapsed={collapsed} /></div>
        <div className="p-2">
          <Button variant="ghost" className={cn('w-full', collapsed ? 'px-0' : 'justify-start px-3')} onClick={toggle} aria-expanded={!collapsed} aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}>
            {collapsed ? <PanelLeftOpen /> : <><PanelLeftClose />Collapse</>}
          </Button>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="no-print sticky top-0 z-30 flex h-14 items-center gap-3 border-b border-line bg-panel px-3 sm:px-5">
          <DialogPrimitive.Root open={drawer} onOpenChange={setDrawer}>
            <DialogPrimitive.Trigger asChild><Button variant="ghost" size="icon" className="md:hidden" aria-label="Open menu"><Menu /></Button></DialogPrimitive.Trigger>
            <DialogPrimitive.Portal>
              <DialogPrimitive.Overlay className="fixed inset-0 z-40 bg-black/60" />
              <DialogPrimitive.Content aria-describedby={undefined} className="fixed inset-y-0 left-0 z-50 w-64 overflow-y-auto border-r border-line bg-panel focus:outline-none">
                <DialogPrimitive.Title className="sr-only">Menu</DialogPrimitive.Title>
                <div className="flex h-14 items-center justify-between px-4"><Logo /><DialogPrimitive.Close asChild><Button variant="ghost" size="icon" aria-label="Close menu"><X /></Button></DialogPrimitive.Close></div>
                <Navigation onNavigate={() => setDrawer(false)} />
              </DialogPrimitive.Content>
            </DialogPrimitive.Portal>
          </DialogPrimitive.Root>
          <CommandBar />
          <div className="ml-auto flex shrink-0 items-center gap-1 sm:gap-3">
            <DataBadge />
            <Link to="/settings" className="hidden max-w-40 truncate text-soft hover:text-ink lg:block">{user?.display_name}</Link>
            {!IS_DEMO && <Tooltip content="Sign out" side="bottom"><Button variant="ghost" size="icon" aria-label="Sign out" onClick={signOut}><LogOut /></Button></Tooltip>}
          </div>
        </header>
        {IS_DEMO && (
          <p className="no-print border-b border-line bg-raised px-3 py-2 text-[13px] text-soft sm:px-5 lg:px-7">
            Online demo with recorded data. The companies and prices are simulated, the analyst answers its suggested questions, and changes are not saved.{' '}
            <a href="https://github.com/Shyamgit11/FINVEST" className="text-link hover:underline">Run the full app</a>
          </p>
        )}
        <main id="main" tabIndex={-1} className="print-area mx-auto w-full max-w-[1560px] flex-1 px-3 py-5 focus:outline-none sm:px-5 lg:px-7">
          <ErrorBoundary key={pathname}>
            <Suspense fallback={<div role="status" aria-label="Loading"><Skeleton className="h-8 w-56" /><Skeleton className="mt-5 h-96 w-full" /></div>}><Outlet /></Suspense>
          </ErrorBoundary>
        </main>
        <footer className="px-3 pb-5 text-[13px] text-muted sm:px-5 lg:px-7">FINVEST AI supports research. It does not give investment advice.</footer>
      </div>
    </div>
  )
}
