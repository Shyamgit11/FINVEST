import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, HashRouter } from 'react-router-dom'
import { Toaster } from 'sonner'
import App from './App'
import { TooltipProvider } from './components/ui/tooltip'
import { AuthProvider } from './hooks/AuthProvider'
import { ApiError } from './services/api'
import './index.css'

// The static demo has no server to send every address to index.html, so its routes follow a #.
const Router = import.meta.env.MODE === 'demo' ? HashRouter : BrowserRouter

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 60_000,
      refetchOnWindowFocus: false,
      // Retrying a 4xx gives the same answer; only connection and server faults are worth another try.
      retry: (count, error) => count < 2 && !(error instanceof ApiError && error.status >= 400 && error.status < 500),
    },
  },
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <Router>
        <AuthProvider>
          <TooltipProvider delayDuration={200}><App /></TooltipProvider>
        </AuthProvider>
      </Router>
      <Toaster theme="dark" position="bottom-right" toastOptions={{ style: { background: '#17233a', border: '1px solid #3a4c6e', color: '#e8edf6', borderRadius: 4, fontFamily: 'inherit' } }} />
    </QueryClientProvider>
  </StrictMode>,
)
