/** Server state. Keys start with the resource name so that mutations can refresh related data. */
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { api } from '@/services/api'
import type {
  Company, ComparedPortfolio, Conversation, ConversationDetail, DataMeta, DocumentItem, Earnings, Filters, History, IndexQuote,
  Movers, NewsItem, Peers, Performance, Portfolio, PortfolioSummary, Report, ReportDetail, RiskResponse, SavedScreen,
  ScreenResult, Sector, Statements, SymbolMatch, SystemStatus, Transaction, TransactionInput, WatchlistRow,
} from '@/types/api'

const path = encodeURIComponent
const get = <T,>(key: unknown[], url: string, enabled = true) => ({ queryKey: key, queryFn: ({ signal }: { signal: AbortSignal }) => api.get<T>(url, signal), enabled })

export const useStatus = () => useQuery(get<SystemStatus>(['status'], '/status'))
export const useIndices = () => useQuery(get<IndexQuote[]>(['market', 'indices'], '/market/indices'))
export const useMovers = () => useQuery(get<Movers>(['market', 'movers'], '/market/movers'))
export const useSectors = () => useQuery(get<Sector[]>(['market', 'sectors'], '/market/sectors'))
export const useNews = (ticker?: string) => useQuery(get<NewsItem[]>(['market', 'news', ticker ?? 'all'], `/market/news${ticker ? `?ticker=${path(ticker)}` : ''}`))
export const useEarnings = () => useQuery(get<Earnings[]>(['market', 'earnings'], '/market/earnings'))
export const useSymbolSearch = (q: string) => useQuery({ ...get<SymbolMatch[]>(['search', q], `/market/search?q=${path(q)}`, q.trim().length > 0), placeholderData: keepPreviousData })

export const useCompany = (t: string) => useQuery(get<Company>(['company', t], `/companies/${path(t)}`, !!t))
export const useHistory = (t: string, range: string) => useQuery({ ...get<History>(['company', t, 'history', range], `/companies/${path(t)}/history?range=${range}`, !!t), placeholderData: keepPreviousData })
export const useStatements = (t: string, frequency: string) => useQuery({ ...get<Statements>(['company', t, 'statements', frequency], `/companies/${path(t)}/statements?frequency=${frequency}`, !!t), placeholderData: keepPreviousData })
export const usePeers = (t: string) => useQuery(get<Peers>(['company', t, 'peers'], `/companies/${path(t)}/peers`, !!t))

export const usePortfolios = () => useQuery(get<Portfolio[]>(['portfolios'], '/portfolios'))
export const useSummary = (id: string) => useQuery(get<PortfolioSummary>(['portfolios', id, 'summary'], `/portfolios/${id}`, !!id))
export const usePerformance = (id: string) => useQuery(get<Performance>(['portfolios', id, 'performance'], `/portfolios/${id}/performance`, !!id))
export const useTransactions = (id: string) => useQuery(get<Transaction[]>(['portfolios', id, 'transactions'], `/portfolios/${id}/transactions`, !!id))
export const useComparison = (enabled: boolean) => useQuery(get<{ meta: DataMeta; portfolios: ComparedPortfolio[] }>(['portfolios', 'compare'], '/portfolios/compare', enabled))
export const useRisk = (id: string, options: { confidence: number; lookback?: number; riskFree?: number }) => {
  const params = new URLSearchParams({ confidence: String(options.confidence) })
  if (options.lookback) params.set('lookback', String(options.lookback))
  if (options.riskFree !== undefined) params.set('risk_free', String(options.riskFree))
  return useQuery({ ...get<RiskResponse>(['portfolios', id, 'risk', params.toString()], `/portfolios/${id}/risk?${params}`, !!id), placeholderData: keepPreviousData })
}

export const useScreen = (filters: Filters, sort: string, descending: boolean) => useQuery({
  queryKey: ['screener', filters, sort, descending],
  queryFn: ({ signal }) => api.post<ScreenResult>('/screener', { filters, sort, descending }, signal),
  placeholderData: keepPreviousData,
})
export const useSavedScreens = () => useQuery(get<SavedScreen[]>(['screens'], '/screens'))
export const useWatchlist = () => useQuery(get<WatchlistRow[]>(['watchlist'], '/watchlist'))
export const useDocuments = () => useQuery(get<DocumentItem[]>(['documents'], '/documents'))
export const useConversations = () => useQuery(get<Conversation[]>(['conversations'], '/ai/conversations'))
export const useConversation = (id: string | null) => useQuery(get<ConversationDetail>(['conversations', id], `/ai/conversations/${id}`, !!id))
export const useReports = () => useQuery(get<Report[]>(['reports'], '/reports'))
export const useReport = (id: string | undefined) => useQuery(get<ReportDetail>(['reports', id], `/reports/${id}`, !!id))

/** A mutation that refreshes every query whose key starts with one of the given names. */
export function useChange<Input, Output = void>(action: (input: Input) => Promise<Output>, refresh: string[]) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: action,
    onSuccess: () => Promise.all(refresh.map((key) => client.invalidateQueries({ queryKey: [key] }))),
  })
}

export const useAddTransaction = (portfolioId: string) =>
  useChange((body: TransactionInput) => api.post<Transaction>(`/portfolios/${portfolioId}/transactions`, body), ['portfolios'])
export const useSetWatched = () =>
  useChange(({ ticker, watched, note = '' }: { ticker: string; watched: boolean; note?: string }) =>
    watched ? api.put<void>(`/watchlist/${path(ticker)}`, { note }) : api.delete(`/watchlist/${path(ticker)}`), ['watchlist'])

const STORAGE_KEY = 'finvest.portfolio'
function stored(): string {
  try { return localStorage.getItem(STORAGE_KEY) ?? '' } catch { return '' }
}

/** The portfolio shown on Overview, Portfolio and Risk. Remembered between visits. */
export function useSelectedPortfolio() {
  const query = usePortfolios()
  const [wanted, setWanted] = useState(stored)
  const list = query.data ?? []
  const selected = list.find((p) => p.id === wanted) ?? list[0]
  const select = (id: string) => {
    setWanted(id)
    try { localStorage.setItem(STORAGE_KEY, id) } catch { /* storage may be blocked */ }
  }
  return { query, list, selected, id: selected?.id ?? '', select }
}

export function useDebounced<T>(value: T, delay = 250): T {
  const [settled, setSettled] = useState(value)
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), delay)
    return () => clearTimeout(timer)
  }, [value, delay])
  return settled
}
