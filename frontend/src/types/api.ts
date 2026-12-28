/** Response shapes of the FINVEST API. Mirrors backend/app/schemas. */

export interface DataMeta { mode: 'demo' | 'live'; provider: string; as_of: string | null; label: string; note: string }
export interface User { id: string; email: string; display_name: string; is_guest: boolean; risk_free_rate: number; lookback_days: number }
export interface Session { access_token: string; expires_in: number; user: User }

export interface Quote { ticker: string; name: string; price: number; change: number; change_pct: number; volume: number | null; as_of: string }
export interface IndexQuote extends Quote { description: string; sparkline: number[] }
export interface Movers { gainers: Quote[]; losers: Quote[]; active: Quote[] }
export interface Sector { sector: string; day_pct: number; month_pct: number; ytd_pct: number; companies: number }
export interface NewsItem { headline: string; summary: string; published_at: string; source: string; url: string | null; tickers: string[]; simulated: boolean }
export interface Earnings { ticker: string; name: string; report_date: string; period_end: string | null; eps_estimate: number | null; simulated: boolean }
export interface SymbolMatch { ticker: string; name: string; sector: string | null; region: string | null }

export interface Profile {
  ticker: string; name: string; sector: string | null; industry: string | null; description: string | null
  currency: string; exchange: string | null; shares_outstanding: number | null; source: string; source_date: string | null
}
export interface MetricInput { label: string; value: number | null; unit: string; period: string }
export interface Metric {
  key: string; label: string; group: string; kind: 'reported' | 'calculated'; unit: string; value: number | null
  period: string; formula: string; explanation: string; reason: string | null; inputs: MetricInput[]
}
export interface Company { meta: DataMeta; profile: Profile; quote: Quote; high_52w: number; low_52w: number; metrics: Record<string, Metric> }
export interface Bar { date: string; open: number; high: number; low: number; close: number; volume: number }
export interface History { meta: DataMeta; ticker: string; bars: Bar[] }

export type StatementLine =
  | 'revenue' | 'cost_of_revenue' | 'gross_profit' | 'research_development' | 'selling_general_admin'
  | 'depreciation_amortization' | 'operating_income' | 'interest_expense' | 'pretax_income' | 'income_tax' | 'net_income'
  | 'ebitda' | 'diluted_shares' | 'eps' | 'cash' | 'receivables' | 'inventory' | 'current_assets' | 'property_plant_equipment'
  | 'goodwill_intangibles' | 'total_assets' | 'payables' | 'short_term_debt' | 'current_liabilities' | 'long_term_debt'
  | 'total_debt' | 'total_liabilities' | 'total_equity' | 'operating_cash_flow' | 'capital_expenditure' | 'free_cash_flow'
  | 'dividends_paid' | 'share_repurchases' | 'net_borrowing' | 'net_change_in_cash'
export type Period = Record<StatementLine, number | null> & {
  label: string; period_end: string; reported_on: string | null; frequency: string; currency: string; source: string
}
export interface Statements { meta: DataMeta; ticker: string; name: string; frequency: string; periods: Period[] }

export interface Snapshot {
  ticker: string; name: string; sector: string | null; industry: string | null; price: number; change_pct: number
  market_cap: number | null; pe: number | null; pb: number | null; ps: number | null; ev_ebitda: number | null
  revenue_growth: number | null; roe: number | null; debt_to_equity: number | null; operating_margin: number | null
  net_margin: number | null; dividend_yield: number | null
}
export interface Peers { meta: DataMeta; scope: string; peers: Snapshot[]; medians: Record<string, number | null> }

export interface Range { min: number | null; max: number | null }
export type RangeField = 'market_cap' | 'pe' | 'revenue_growth' | 'roe' | 'debt_to_equity' | 'net_margin' | 'operating_margin' | 'dividend_yield'
export type Filters = { search: string; sectors: string[] } & Partial<Record<RangeField, Range>>
export interface ScreenResult { meta: DataMeta; total: number; universe_size: number; sectors: string[]; rows: Snapshot[]; coverage_note: string }
export interface SavedScreen { id: string; name: string; filters: Filters; created_at: string }

export interface Portfolio { id: string; name: string; description: string; created_at: string }
export interface Holding {
  ticker: string; name: string; sector: string; quantity: number; average_cost: number; cost_basis: number
  price: number | null; value: number | null; day_change: number | null; day_change_pct: number | null
  unrealised: number | null; unrealised_pct: number | null; realised: number; dividends: number; weight: number | null; contribution: number | null
}
export interface Slice { name: string; value: number; weight: number }
export interface PortfolioSummary {
  meta: DataMeta; portfolio: Portfolio; value: number; cost_basis: number; day_change: number; day_change_pct: number | null
  unrealised: number; unrealised_pct: number | null; realised: number; dividends: number; fees: number
  total_return: number; total_return_pct: number | null; holdings: Holding[]; closed: Holding[]
  allocation: Slice[]; sectors: Slice[]; warnings: string[]
}
export type TransactionKind = 'BUY' | 'SELL' | 'DIVIDEND'
export interface TransactionInput { ticker: string; kind: TransactionKind; trade_date: string; quantity: number; price: number; fees: number }
export interface Transaction extends TransactionInput { id: string }
export interface PerformancePoint { date: string; value: number; invested: number; return: number; benchmark: number; drawdown: number }
export interface Performance {
  meta: DataMeta; benchmark: string; series: PerformancePoint[]; monthly: { month: string; portfolio: number; benchmark: number }[]
  stats: Record<string, number | null>; benchmark_stats: Record<string, number | null>; start: string | null; end: string | null; warnings: string[]
}
export interface ComparedPortfolio {
  id: string; name: string; value: number; start: string; total_return: number; cagr: number | null; volatility: number | null
  sharpe: number | null; max_drawdown: number; series: { date: string; return: number }[]
}

export interface Loss { pct: number; amount: number }
export type RiskMetricKey = 'daily_std' | 'volatility' | 'annual_return' | 'sharpe' | 'sortino' | 'beta' | 'max_drawdown'
export interface Risk {
  meta: DataMeta; portfolio: Portfolio; warnings: string[]; available: true; value: number; benchmark: string
  metrics: Record<RiskMetricKey, number | null>; benchmark_metrics: Record<RiskMetricKey, number | null>
  drawdown_dates: { peak: string | null; trough: string | null; recovered: string | null }
  var: { confidence: number; historical: Loss; parametric: Loss; cornish_fisher: Loss; cvar_historical: Loss; cvar_parametric: Loss }
  backtest: { observations: number; breaches: number; expected: number; p_value: number; consistent: boolean } | null
  stress: { shock: number; pct: number; amount: number }[]
  contributions: { ticker: string; weight: number; risk_share: number; volatility: number; beta: number | null }[]
  correlation: { tickers: string[]; matrix: (number | null)[][] }
  distribution: { from: number; to: number; count: number }[]
  drawdowns: { date: string; value: number }[]
  rolling_volatility: { date: string; portfolio: number; benchmark: number | null }[]
  assumptions: { risk_free_rate: number; observations: number; start: string; end: string; frequency: string; returns: string; weights: string; horizon: string }
}
export type RiskResponse = Risk | { meta: DataMeta; portfolio: Portfolio; warnings: string[]; available: false; reason: string }

export interface WatchlistRow { ticker: string; name: string; note: string; quote: Quote | null; snapshot: Snapshot | null; sparkline: number[] }

export interface Evidence {
  id: string; kind: 'fact' | 'calculation' | 'document' | 'definition'; label: string; value: number | null; unit: string | null
  display: string; period: string | null; source: string; formula: string | null; ticker: string | null; document_id: string | null; page: number | null
}
export type ClaimKind = 'fact' | 'calculation' | 'interpretation' | 'unverified'
export interface Claim { kind: ClaimKind; text: string; evidence: string[]; issue: string | null }
export interface Analysis {
  summary: string; summary_verified: boolean; sections: { heading: string; claims: Claim[] }[]; limitations: string[]; follow_ups: string[]
  evidence: Evidence[]; verification: { claims: number; verified: number; unverified: number; removed_citations: number }
  engine: string; engine_mode: 'demo' | 'live'; data_mode: 'demo' | 'live'; tickers: string[]; disclaimer: string
}
export interface Conversation { id: string; title: string; created_at: string; updated_at: string }
export interface Message { id: number; role: 'user' | 'assistant'; content: string; analysis: Analysis | null; created_at: string }
export interface ConversationDetail extends Conversation { messages: Message[] }
export interface AskResponse { conversation: Conversation; question: Message; answer: Message }

export interface DocumentItem {
  id: string; title: string; kind: string; ticker: string | null; page_count: number; embedding_model: string; is_sample: boolean; created_at: string; chunk_count: number
}
export interface Passage { document_id: string; document_title: string; page: number; text: string; score: number }
export interface Report { id: string; ticker: string; title: string; data_mode: string; created_at: string }
export interface ReportDetail extends Report { content: { company: Company; peers: Peers; analysis: Analysis } }

export interface SystemStatus {
  version: string; data: DataMeta; ai: { name: string; mode: 'demo' | 'live' }; embeddings: { name: string; mode: string }
  database: string; cache: string; guest_access: boolean; max_upload_mb: number
}
