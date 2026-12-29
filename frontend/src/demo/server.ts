/** Stands in for the API in the static online demo (vite build --mode demo).
 *  It replays answers that scripts/record_demo.py took from the real backend. Nothing is sent or saved. */
import type { Analysis, Conversation, ConversationDetail, Filters, History, Message, RangeField, ReportDetail, ScreenResult, Snapshot, SymbolMatch } from '@/types/api'
import { RANGE_FIELDS } from '@/utils/filters'

const SESSIONS: Record<string, number> = { '1M': 21, '3M': 63, '6M': 126, '1Y': 252, '3Y': 756 }
const READ_ONLY = 'This online demo is read-only. Run the app from GitHub to make changes.'
const NOT_RECORDED = 'This online demo can only answer its suggested questions. Pick one of those, or run the app from GitHub to ask your own.'

type Recorded = ReportDetail & { markdown: string }
type ScreenBody = { filters: Filters; sort: keyof Snapshot; descending: boolean }
type AskBody = { question: string; conversation_id: string | null; tickers: string[]; document_ids: string[] }

const conversations = new Map<string, ConversationDetail>()
const reports = new Map<string, Recorded>()
let messageId = 1

const reply = (body: unknown, status = 200) => new Response(status === 204 ? null : JSON.stringify(body), { status })
const refuse = (status: number, code: string, message: string) => reply({ error: { code, message } }, status)
const slug = (path: string) => path.replace(/[^A-Za-z0-9.]+/g, '_').replace(/^_|_$/g, '')

async function recorded<T>(name: string): Promise<T | null> {
  const response = await fetch(`${import.meta.env.BASE_URL}data/${slug(name)}.json`)
  if (response.status === 404) return null
  if (!response.ok) throw new Error(`Recording ${name}: ${response.status}`)
  return response.json()
}

/** The same rules as screen() in backend/app/services/market.py. */
export function screen(all: ScreenResult, { filters, sort, descending }: ScreenBody): ScreenResult {
  const needle = filters.search.trim().toLowerCase()
  const inRange = (row: Snapshot, field: RangeField) => {
    const { min = null, max = null } = filters[field] ?? {}
    if (min === null && max === null) return true
    const value = row[field]
    return value !== null && (min === null || value >= min) && (max === null || value <= max)
  }
  const rows = all.rows.filter((row) =>
    `${row.ticker} ${row.name} ${row.industry ?? ''}`.toLowerCase().includes(needle)
    && (!filters.sectors.length || filters.sectors.includes(row.sector ?? ''))
    && RANGE_FIELDS.every((f) => inRange(row, f.key)))
  rows.sort((a, b) => {
    const [x, y] = [a[sort], b[sort]]
    if (x === null || y === null) return Number(x === null) - Number(y === null) // missing values always sort last
    return (x < y ? -1 : x > y ? 1 : 0) * (descending ? -1 : 1)
  })
  return { ...all, rows, total: rows.length }
}

async function ask({ question, conversation_id, tickers }: AskBody): Promise<Response> {
  const existing = conversation_id ? conversations.get(conversation_id) : undefined
  const context = tickers.length ? tickers : (existing?.messages.at(-1)?.analysis?.tickers ?? [])
  const index = await recorded<Record<string, number>>('answers')
  const found = index?.[`${question}|${[...context].sort().join(',')}`] ?? index?.[`${question}|`]
  const analysis = found === undefined ? null : await recorded<Analysis>(`answer-${found}`)
  if (!analysis) return refuse(422, 'not_recorded', NOT_RECORDED)

  const now = new Date().toISOString()
  const conversation: Conversation = { id: existing?.id ?? crypto.randomUUID(), title: existing?.title ?? question, created_at: existing?.created_at ?? now, updated_at: now }
  const message = (role: Message['role'], content: string, a: Analysis | null): Message => ({ id: messageId++, role, content, analysis: a, created_at: now })
  const pair = { question: message('user', question, null), answer: message('assistant', analysis.summary, analysis) }
  conversations.set(conversation.id, { ...conversation, messages: [...(existing?.messages ?? []), pair.question, pair.answer] })
  return reply({ conversation, ...pair })
}

async function read(path: string): Promise<Response> {
  const url = new URL(path, 'https://demo.invalid')
  const parts = url.pathname.split('/').filter(Boolean).map(decodeURIComponent)

  if (parts[0] === 'ai') {
    if (!parts[2]) return reply([...conversations.values()].map(({ id, title, created_at, updated_at }) => ({ id, title, created_at, updated_at })).reverse())
    const conversation = conversations.get(parts[2])
    return conversation ? reply(conversation) : refuse(404, 'not_found', 'This conversation is no longer here. The demo forgets them when the page reloads.')
  }
  if (parts[0] === 'reports') {
    if (!parts[1]) return reply([...reports.values()].map(({ id, ticker, title, data_mode, created_at }) => ({ id, ticker, title, data_mode, created_at })).reverse())
    const report = reports.get(parts[1])
    if (!report) return refuse(404, 'not_found', 'This note is no longer here. The demo forgets notes when the page reloads.')
    return parts[2] === 'markdown' ? new Response(report.markdown) : reply(report)
  }
  if (url.pathname === '/market/search') {
    const q = (url.searchParams.get('q') ?? '').trim().toLowerCase()
    const all = (await recorded<SymbolMatch[]>('symbols')) ?? []
    return reply(all.filter((m) => `${m.ticker} ${m.name}`.toLowerCase().includes(q)).slice(0, 10))
  }
  if (url.pathname === '/documents/search') return refuse(422, 'not_recorded', 'Document search needs the full app. Ask the analyst what the annual report says about supply risk to see it at work.')
  if (parts[0] === 'companies' && (parts[2] === 'history' || parts[2] === 'close')) {
    const history = await recorded<History>(`/companies/${parts[1].toUpperCase()}/history?range=MAX`)
    if (!history) return refuse(404, 'unknown_ticker', `${parts[1]} is not in the demo market.`)
    if (parts[2] === 'history') return reply({ ...history, bars: history.bars.slice(-(SESSIONS[url.searchParams.get('range') ?? '1Y'] ?? history.bars.length)) })
    const bar = history.bars.findLast((b) => b.date <= (url.searchParams.get('on') ?? ''))
    return bar ? reply({ date: bar.date, close: bar.close }) : refuse(404, 'not_found', 'There is no price on or before that date.')
  }
  if (parts[0] === 'companies') parts[1] = parts[1].toUpperCase()
  const data = await recorded(`${parts.join('/')}${url.search}`)
  return data === null ? refuse(404, 'not_found', 'This is not part of the online demo.') : reply(data)
}

export async function answer(path: string, init: RequestInit): Promise<Response> {
  const method = init.method ?? 'GET'
  if (method === 'GET') return read(path)
  if (path === '/auth/refresh' || path === '/auth/demo') return reply(await recorded('session'))

  const body = typeof init.body === 'string' ? JSON.parse(init.body) : null
  if (path === '/screener') return reply(screen((await recorded<ScreenResult>('screener'))!, body))
  if (path === '/ai/ask') return ask(body)
  if (path === '/reports') {
    const report = await recorded<Recorded>(`report-${String(body.ticker).toUpperCase()}`)
    if (!report) return refuse(404, 'unknown_ticker', `${body.ticker} is not in the demo market.`)
    reports.set(report.id, { ...report, created_at: new Date().toISOString() })
    return reply(reports.get(report.id))
  }
  const [, kind, id] = path.match(/^\/(ai\/conversations|reports)\/([^/]+)$/) ?? []
  if (method === 'DELETE' && kind) {
    if (kind === 'reports') reports.delete(id)
    else conversations.delete(id)
    return reply(null, 204)
  }
  return refuse(403, 'read_only', READ_ONLY)
}
