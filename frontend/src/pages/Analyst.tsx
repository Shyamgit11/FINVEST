import { useMutation, useQueryClient } from '@tanstack/react-query'
import { ArrowUp, Plus, Trash2, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { toast } from 'sonner'
import { AnalysisView } from '@/components/AnalysisView'
import { CompanyPicker } from '@/components/CompanyPicker'
import { Loaded, TickerText } from '@/components/common'
import { Button } from '@/components/ui/button'
import { Badge, Checkbox, Skeleton } from '@/components/ui/misc'
import { useChange, useConversation, useConversations, useDocuments, useStatus } from '@/hooks/queries'
import { api } from '@/services/api'
import type { AskResponse, ConversationDetail } from '@/types/api'
import { cn } from '@/utils/cn'
import { moment } from '@/utils/format'

const FOR_COMPANY = ['Analyse this company’s financial health', 'Explain the latest quarterly results', 'What are the main financial risks?', 'Explain the change in profitability']
const STARTERS = ['Analyse Haldenmoor’s financial health', 'Compare HLDN.SIM and QVRA.SIM', 'What are Karthane’s financial risks?', 'What does the annual report say about supply risk?', 'Explain what P/E and return on equity mean']
const LIVE_STARTERS = ['Explain what P/E and return on equity mean', 'What do my documents say about risk?']

export default function Analyst() {
  const client = useQueryClient()
  const [params, setParams] = useSearchParams()
  const id = params.get('c')
  const [tickers, setTickers] = useState<string[]>(() => { const t = params.get('ticker'); return t ? [t.toUpperCase()] : [] })
  const [documentIds, setDocumentIds] = useState<string[]>(() => { const d = params.get('document'); return d ? [d] : [] })
  const [text, setText] = useState('')
  const status = useStatus()
  const conversations = useConversations()
  const conversation = useConversation(id)
  const documents = useDocuments()
  const latest = useRef<HTMLHeadingElement>(null)

  const ask = useMutation({
    mutationFn: (question: string) => api.post<AskResponse>('/ai/ask', { question, conversation_id: id, tickers, document_ids: documentIds }),
    onSuccess: (r) => {
      client.setQueryData<ConversationDetail>(['conversations', r.conversation.id], (old) => ({ ...r.conversation, messages: [...(old?.messages ?? []), r.question, r.answer] }))
      client.invalidateQueries({ queryKey: ['conversations'], exact: true })
      setParams({ c: r.conversation.id }, { replace: true })
    },
    onError: (_, question) => setText(question), // nothing typed is lost
  })
  const remove = useChange((c: string) => api.delete(`/ai/conversations/${c}`), ['conversations'])
  const messages = id ? (conversation.data?.messages ?? []) : []
  const pending = ask.isPending ? ask.variables : null

  useEffect(() => { if (messages.length || pending) latest.current?.scrollIntoView({ block: 'start' }) }, [messages.length, pending])

  const send = (question: string) => {
    const q = question.trim()
    if (!q || ask.isPending) return
    setText('')
    ask.mutate(q)
  }
  const start = () => { ask.reset(); setText(''); setTickers([]); setDocumentIds([]); setParams({}) }
  const last = messages.at(-1)?.analysis
  const starters = tickers.length ? FOR_COMPANY : status.data?.data.mode === 'live' ? LIVE_STARTERS : STARTERS

  return (
    <div className="panes lg:h-[calc(100dvh-9.5rem)] lg:min-h-[34rem] lg:grid-cols-[16rem_minmax(0,1fr)]">
      <aside className="order-2 flex min-h-0 flex-col overflow-y-auto lg:order-1">
        <div className="p-3"><Button variant="outline" className="w-full" onClick={start}><Plus />New conversation</Button></div>
        <div className="border-b border-line px-4 pb-4">
          <h2 className="mb-2 font-semibold">Focus on</h2>
          {tickers.map((t) => (
            <div key={t} className="mb-1.5 flex items-center justify-between rounded-md bg-raised py-1 pr-1 pl-3"><TickerText ticker={t} /><Button variant="ghost" size="icon" className="size-7" aria-label={`Remove ${t}`} onClick={() => setTickers(tickers.filter((x) => x !== t))}><X /></Button></div>
          ))}
          {tickers.length < 2 && <CompanyPicker value="" onChange={(t) => !tickers.includes(t) && setTickers([...tickers, t])} placeholder={tickers.length ? 'Add one to compare' : 'Add a company'} />}
          <h3 className="mt-4 mb-1 text-[13px] text-muted">Search only these documents</h3>
          <Loaded query={documents} height="h-8" className="p-0">
            {(d) => d.length ? <>{d.slice(0, 8).map((x) => <Checkbox key={x.id} checked={documentIds.includes(x.id)} onChange={(on) => setDocumentIds(on ? [...documentIds, x.id].slice(-5) : documentIds.filter((i) => i !== x.id))}><span className="line-clamp-2">{x.title}</span></Checkbox>)}</>
              : <p className="text-[13px] text-soft">None yet. <Link to="/reports?tab=documents" className="text-link hover:underline">Upload a report</Link></p>}
          </Loaded>
        </div>
        <div className="p-2">
          <h2 className="px-2 py-1.5 font-semibold">History</h2>
          <Loaded query={conversations} height="h-20">
            {(rows) => rows.length ? (
              <ul>{rows.map((c) => (
                <li key={c.id} className={cn('group flex items-center rounded-md', c.id === id ? 'bg-raised' : 'hover:bg-raised/60')}>
                  <button type="button" className="min-w-0 flex-1 px-2 py-1.5 text-left" onClick={() => { ask.reset(); setParams({ c: c.id }) }}><span className="block truncate">{c.title}</span><span className="block text-[13px] text-muted">{moment(c.updated_at)}</span></button>
                  <Button variant="ghost" size="icon" className="size-7 opacity-0 group-focus-within:opacity-100 group-hover:opacity-100 pointer-coarse:opacity-100" aria-label={`Delete conversation: ${c.title}`} onClick={() => remove.mutate(c.id, { onSuccess: () => { if (c.id === id) start() }, onError: (e) => toast.error(e.message) })}><Trash2 /></Button>
                </li>
              ))}</ul>
            ) : <p className="px-2 text-[13px] text-muted">Your questions are kept here.</p>}
          </Loaded>
        </div>
      </aside>

      <section className="order-1 flex min-h-[70dvh] min-w-0 flex-col lg:order-2 lg:min-h-0" aria-label="Conversation">
        <header className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-3">
          <h1 className="text-lg font-semibold">AI Analyst</h1>
          {status.data && <Badge tone={status.data.ai.mode === 'demo' ? 'warn' : 'neutral'}>{status.data.ai.name}</Badge>}
        </header>
        <div className="min-h-0 flex-1 overflow-y-auto px-4 py-5 sm:px-6" aria-live="polite">
          {id && conversation.isError && <p role="alert" className="text-soft">{conversation.error.message}</p>}
          {id && conversation.isPending && !conversation.isError && <Skeleton className="h-40 w-full max-w-3xl" />}
          {!messages.length && !pending && !(id && conversation.isPending) && (
            <div className="max-w-2xl">
              <h2 className="text-xl font-semibold">What do you want to understand?</h2>
              <p className="mt-1 text-soft">Answers use the figures and documents in FINVEST. Each point is marked as a reported fact, a calculation or an interpretation, and links to its source.</p>
              <ul className="mt-5 divide-y divide-line border-y border-line">
                {starters.map((s) => <li key={s}><button type="button" onClick={() => send(s)} className="w-full px-1 py-2.5 text-left hover:bg-raised">{s}</button></li>)}
              </ul>
            </div>
          )}
          <div className="grid gap-6">
            {messages.map((m, i) => m.role === 'user'
              ? <h2 key={m.id} ref={!pending && i === messages.length - 2 ? latest : undefined} className="scroll-mt-20 border-t border-line pt-6 text-lg font-semibold first:border-0 first:pt-0">{m.content}</h2>
              : m.analysis ? <AnalysisView key={m.id} analysis={m.analysis} /> : <p key={m.id}>{m.content}</p>)}
            {pending && <><h2 ref={latest} className="scroll-mt-20 border-t border-line pt-6 text-lg font-semibold first:border-0 first:pt-0">{pending}</h2><div role="status" className="grid max-w-3xl gap-2"><p className="text-soft">Gathering figures and checking sources</p><Skeleton className="h-4 w-full" /><Skeleton className="h-4 w-4/5" /></div></>}
          </div>
          {last && !pending && last.follow_ups.length > 0 && (
            <div className="mt-5 flex flex-wrap gap-2">{last.follow_ups.map((f) => <Button key={f} variant="outline" size="sm" className="h-auto min-h-8 py-1 text-left whitespace-normal" onClick={() => send(f)}>{f}</Button>)}</div>
          )}
        </div>
        <form className="border-t border-line p-3" onSubmit={(e) => { e.preventDefault(); send(text) }}>
          {ask.isError && <p role="alert" className="mb-2 px-1 text-down">{ask.error.message}</p>}
          <div className="flex items-end gap-2 rounded-md border border-edge bg-page p-1.5 focus-within:border-link">
            <textarea
              aria-label="Your question" rows={1} maxLength={1500} value={text} placeholder="Ask about a company or a document"
              className="field-sizing-content max-h-40 min-h-8 flex-1 resize-none bg-transparent px-2 py-1.5 outline-none"
              onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(text) } }}
            />
            <Button type="submit" size="icon" className="size-8" aria-label="Ask" disabled={!text.trim() || ask.isPending}><ArrowUp /></Button>
          </div>
        </form>
      </section>
    </div>
  )
}
