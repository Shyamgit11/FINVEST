import { lazy } from 'react'
import { Link, Route, Routes } from 'react-router-dom'
import { PageHeader } from './components/common'
import { Button } from './components/ui/button'
import { useAuth } from './hooks/useAuth'
import { AppLayout, Logo } from './layouts/AppLayout'
import { SignIn } from './pages/SignIn'

const Overview = lazy(() => import('./pages/Overview'))
const Markets = lazy(() => import('./pages/Markets'))
const Company = lazy(() => import('./pages/Company'))
const Portfolio = lazy(() => import('./pages/Portfolio'))
const Analyst = lazy(() => import('./pages/Analyst'))
const Screener = lazy(() => import('./pages/Screener'))
const Statements = lazy(() => import('./pages/Statements'))
const Risk = lazy(() => import('./pages/Risk'))
const Reports = lazy(() => import('./pages/Reports'))
const Report = lazy(() => import('./pages/Report'))
const Watchlist = lazy(() => import('./pages/Watchlist'))
const Settings = lazy(() => import('./pages/Settings'))

function NotFound() {
  return <PageHeader title="Page not found" description="The address may be mistyped, or the page has moved." actions={<Button asChild><Link to="/">Go to overview</Link></Button>} />
}

export default function App() {
  const { user, state, retry } = useAuth()
  if (state === 'loading') return <div role="status" aria-label="Loading" className="grid min-h-dvh place-items-center"><div className="animate-pulse"><Logo /></div></div>
  if (state === 'offline') {
    return (
      <div className="grid min-h-dvh place-items-center p-6">
        <div className="max-w-md">
          <Logo />
          <h1 className="mt-6 text-xl font-semibold">The server is not answering</h1>
          <p className="mt-2 mb-5 text-soft">It may still be starting, which can take a minute on free hosting. Your data is safe.</p>
          <Button onClick={retry}>Try again</Button>
        </div>
      </div>
    )
  }
  if (!user) return <SignIn />
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<Overview />} />
        <Route path="markets" element={<Markets />} />
        <Route path="companies/:ticker" element={<Company />} />
        <Route path="portfolio" element={<Portfolio />} />
        <Route path="analyst" element={<Analyst />} />
        <Route path="screener" element={<Screener />} />
        <Route path="statements" element={<Statements />} />
        <Route path="risk" element={<Risk />} />
        <Route path="reports" element={<Reports />} />
        <Route path="reports/:id" element={<Report />} />
        <Route path="watchlist" element={<Watchlist />} />
        <Route path="settings" element={<Settings />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}
