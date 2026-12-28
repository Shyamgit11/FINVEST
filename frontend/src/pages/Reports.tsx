import { FileText, Search, Trash2, Upload } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { toast } from 'sonner'
import { CompanyPicker } from '@/components/CompanyPicker'
import { Empty, ErrorNote, Loaded, PageHeader, Pane } from '@/components/common'
import { Button } from '@/components/ui/button'
import { ConfirmDialog } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Field } from '@/components/ui/label'
import { Badge } from '@/components/ui/misc'
import { Select } from '@/components/ui/select'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useChange, useDocuments, useReports, useStatus } from '@/hooks/queries'
import { api } from '@/services/api'
import type { DocumentItem, Passage, Report, ReportDetail } from '@/types/api'
import { moment } from '@/utils/format'

const KINDS = ['Annual report', 'Quarterly report', 'Financial statements', 'Earnings call transcript', 'Investor presentation']

function Notes({ initial }: { initial: string }) {
  const [ticker, setTicker] = useState(initial)
  const navigate = useNavigate()
  const reports = useReports()
  const create = useChange((t: string) => api.post<ReportDetail>('/reports', { ticker: t }), ['reports'])
  const remove = useChange((r: Report) => api.delete(`/reports/${r.id}`), ['reports'])
  return (
    <div className="panes lg:grid-cols-[22rem_minmax(0,1fr)]">
      <Pane title="Write a research note">
        <form className="grid gap-3" onSubmit={(e) => { e.preventDefault(); create.mutate(ticker, { onSuccess: (r) => navigate(`/reports/${r.id}`) }) }}>
          <Field id="report-ticker" label="Company"><CompanyPicker id="report-ticker" value={ticker} onChange={setTicker} /></Field>
          {create.isError && <p role="alert" className="text-down">{create.error.message}</p>}
          <Button type="submit" disabled={!ticker || create.isPending}>{create.isPending ? 'Writing the note' : 'Write note'}</Button>
          <p className="text-[13px] text-muted">Covers results, profitability, balance sheet, peers, strengths and weaknesses. The figures are saved as they stand today, so an old note never changes.</p>
        </form>
      </Pane>
      <Pane title="Saved notes" flush>
        <Loaded query={reports}>
          {(rows) => rows.length ? (
            <ul className="divide-y divide-line/70">{rows.map((r) => (
              <li key={r.id} className="flex items-center gap-3 px-4 py-2.5 hover:bg-raised/60">
                <FileText className="size-4 shrink-0 text-muted" />
                <Link to={`/reports/${r.id}`} className="min-w-0 flex-1 hover:underline"><span className="block truncate font-medium">{r.title}</span><span className="text-[13px] text-muted">{r.ticker}, {moment(r.created_at)}{r.data_mode === 'demo' && ', simulated data'}</span></Link>
                <Button variant="ghost" size="icon" aria-label={`Delete ${r.title}`} onClick={() => remove.mutate(r, { onSuccess: () => toast.success('Note deleted'), onError: (e) => toast.error(e.message) })}><Trash2 /></Button>
              </li>
            ))}</ul>
          ) : <Empty title="No notes yet">Choose a company to write the first one.</Empty>}
        </Loaded>
      </Pane>
    </div>
  )
}

function UploadForm() {
  const status = useStatus()
  const [kind, setKind] = useState(KINDS[0])
  const [ticker, setTicker] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [key, setKey] = useState(0)
  const limit = status.data?.max_upload_mb ?? 20
  const tooLarge = !!file && file.size > limit * 1024 * 1024
  const upload = useChange((form: FormData) => api.upload<DocumentItem>('/documents', form), ['documents'])
  const submit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    if (!file || tooLarge) return
    const form = new FormData()
    form.set('file', file)
    form.set('kind', kind)
    form.set('title', String(new FormData(e.currentTarget).get('title') ?? ''))
    if (ticker) form.set('ticker', ticker)
    upload.mutate(form, { onSuccess: (d) => { toast.success(`${d.title}: ${d.page_count} ${d.page_count === 1 ? 'page' : 'pages'} ready to search`); setFile(null); setTicker(''); setKey(key + 1) } })
  }
  return (
    <form key={key} onSubmit={submit} className="grid gap-3">
      <Field id="doc-file" label="File" hint={`PDF, .txt or .md, up to ${limit} MB. Scanned pages without text cannot be read.`} error={tooLarge ? `This file is larger than ${limit} MB.` : undefined}>
        <input id="doc-file" type="file" required accept=".pdf,.txt,.md" onChange={(e) => { setFile(e.target.files?.[0] ?? null); upload.reset() }} className="w-full rounded-md border border-dashed border-edge p-3 text-[13px] text-soft file:mr-3 file:cursor-pointer file:rounded-sm file:border-0 file:bg-line file:px-3 file:py-1.5 file:text-ink" />
      </Field>
      <Field id="doc-kind" label="Type"><Select id="doc-kind" value={kind} onChange={setKind} options={KINDS.map((k) => ({ value: k, label: k }))} /></Field>
      <Field id="doc-title" label="Title (optional)"><Input id="doc-title" name="title" maxLength={200} placeholder="Taken from the file name" /></Field>
      <Field id="doc-ticker" label="Company (optional)" hint="Lets the analyst use it when you ask about that company."><CompanyPicker id="doc-ticker" value={ticker} onChange={setTicker} /></Field>
      {upload.isError && <p role="alert" className="text-down">{upload.error.message}</p>}
      <Button type="submit" disabled={!file || tooLarge || upload.isPending}><Upload />{upload.isPending ? 'Reading the document' : 'Upload document'}</Button>
    </form>
  )
}

function Documents() {
  const documents = useDocuments()
  const [removing, setRemoving] = useState<DocumentItem | null>(null)
  const [term, setTerm] = useState('')
  const remove = useChange((d: DocumentItem) => api.delete(`/documents/${d.id}`), ['documents', 'search-documents'])
  const passages = useQuery({ queryKey: ['search-documents', term], queryFn: ({ signal }) => api.get<Passage[]>(`/documents/search?q=${encodeURIComponent(term)}`, signal), enabled: term.length >= 2 })
  return (
    <div className="panes lg:grid-cols-[22rem_minmax(0,1fr)]">
      <Pane title="Add a document"><UploadForm /></Pane>
      <div className="flex flex-col">
        <Pane title="Your documents" flush>
          <Loaded query={documents}>
            {(rows) => rows.length ? (
              <ul className="divide-y divide-line/70 border-b border-line">{rows.map((d) => (
                <li key={d.id} className="flex flex-wrap items-center gap-3 px-4 py-2.5">
                  <FileText className="size-4 shrink-0 text-muted" />
                  <div className="min-w-0 flex-1"><p className="font-medium">{d.title} {d.is_sample && <Badge tone="warn">Sample</Badge>}</p><p className="text-[13px] text-muted">{d.kind}{d.ticker && `, ${d.ticker}`}, {d.page_count} {d.page_count === 1 ? 'page' : 'pages'}, {d.chunk_count} {d.chunk_count === 1 ? 'passage' : 'passages'}</p></div>
                  <Button variant="outline" size="sm" asChild><Link to={`/analyst?document=${d.id}`}>Ask about it</Link></Button>
                  <Button variant="ghost" size="icon" aria-label={`Delete ${d.title}`} onClick={() => setRemoving(d)}><Trash2 /></Button>
                </li>
              ))}</ul>
            ) : <Empty title="No documents yet">Upload an annual report, then ask the analyst about it or search it here.</Empty>}
          </Loaded>
        </Pane>
        <Pane title="Search inside your documents">
          <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); setTerm(String(new FormData(e.currentTarget).get('q')).trim()) }}>
            <Input name="q" type="search" aria-label="Search inside your documents" placeholder="For example: customer concentration" minLength={2} maxLength={300} required /><Button type="submit" variant="outline"><Search />Search</Button>
          </form>
          {passages.isError && <ErrorNote error={passages.error} className="px-0" />}
          {passages.isFetching && <p role="status" className="mt-4 text-soft">Searching</p>}
          {passages.data && !passages.isFetching && (passages.data.length
            ? <ol className="mt-4 divide-y divide-line/70">{passages.data.map((p, i) => <li key={i} className="py-3"><p className="text-[13px] text-muted">{p.document_title}, page {p.page}</p><p className="mt-0.5 max-w-3xl">{p.text}</p></li>)}</ol>
            : <p className="mt-4 text-soft">No passage matches “{term}”. Try words that the document is likely to use.</p>)}
        </Pane>
      </div>
      <ConfirmDialog open={!!removing} onOpenChange={(o) => !o && setRemoving(null)} title="Delete this document?" description={`${removing?.title} and its search index are removed. Earlier answers keep the passages they quoted.`} action="Delete document" busy={remove.isPending}
        onConfirm={() => removing && remove.mutate(removing, { onSuccess: () => toast.success('Document deleted'), onError: (e) => toast.error(e.message), onSettled: () => setRemoving(null) })} />
    </div>
  )
}

export default function Reports() {
  const [params, setParams] = useSearchParams()
  const initial = (params.get('new') ?? '').toUpperCase()
  return (
    <>
      <PageHeader title="Research Reports" description="Write sourced notes on companies, and keep the filings you want to question." />
      <Tabs value={params.get('tab') ?? 'notes'} onValueChange={(t) => setParams(t === 'notes' ? {} : { tab: t }, { replace: true })}>
        <TabsList aria-label="Research sections"><TabsTrigger value="notes">Research notes</TabsTrigger><TabsTrigger value="documents">Documents</TabsTrigger></TabsList>
        <TabsContent value="notes" className="mt-4"><Notes key={initial} initial={initial} /></TabsContent>
        <TabsContent value="documents" className="mt-4"><Documents /></TabsContent>
      </Tabs>
    </>
  )
}
