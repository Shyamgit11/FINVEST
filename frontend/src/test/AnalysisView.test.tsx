import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { AnalysisView } from '@/components/AnalysisView'
import { TooltipProvider } from '@/components/ui/tooltip'
import type { Analysis } from '@/types/api'

const analysis: Analysis = {
  summary: 'Revenue grew.', summary_verified: true, limitations: [], follow_ups: [], tickers: ['HLDN.SIM'], engine: 'Demo analyst', engine_mode: 'demo', data_mode: 'demo', disclaimer: 'Not investment advice.',
  sections: [{ heading: 'Results', claims: [
    { kind: 'fact', text: 'Revenue was $11.82bn.', evidence: ['F1'], issue: null },
    { kind: 'unverified', text: 'It will be $20bn.', evidence: [], issue: 'No valid source is cited.' },
  ] }],
  evidence: [{ id: 'F1', kind: 'fact', label: 'Revenue', value: 1, unit: 'usd', display: '$11.82bn', period: 'FY2025', source: 'Test source', formula: null, ticker: 'HLDN.SIM', document_id: null, page: null }],
  verification: { claims: 2, verified: 1, unverified: 1, removed_citations: 0 },
}

const show = (a: Analysis) => render(<MemoryRouter><TooltipProvider><AnalysisView analysis={a} /></TooltipProvider></MemoryRouter>)

beforeAll(() => {
  Element.prototype.scrollIntoView = vi.fn()
  vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
})

it('marks claims by kind and explains the ones that failed', () => {
  show(analysis)
  expect(screen.getAllByLabelText('Reported fact').length).toBeGreaterThan(0)
  expect(screen.getByText('No valid source is cited.')).toBeInTheDocument()
  expect(screen.getByText(/1 of 2 claims match/)).toBeInTheDocument()
  expect(screen.getByText(/Figures are simulated/)).toBeInTheDocument()
})

it('opens the source list from a citation', async () => {
  show(analysis)
  const details = screen.getByText(/claims match/).closest('details')!
  expect(details).not.toHaveAttribute('open')
  await userEvent.click(screen.getByRole('button', { name: 'Source F1: Revenue' }))
  expect(details).toHaveAttribute('open')
})

it('warns when the summary holds an unsupported figure', () => {
  show({ ...analysis, summary_verified: false })
  expect(screen.getByText(/does not match any source/)).toBeInTheDocument()
})
