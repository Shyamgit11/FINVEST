import { Download, Printer } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { toast } from 'sonner'
import { AnalysisView } from '@/components/AnalysisView'
import { ErrorNote, Loaded, MetricValue, PageHeader, Row, Rows, SourceNote } from '@/components/common'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/misc'
import { useReport } from '@/hooks/queries'
import { api } from '@/services/api'
import { save } from '@/utils/download'
import { day, money, moment } from '@/utils/format'

const KEYS = ['market_cap', 'revenue', 'revenue_growth', 'ebitda', 'net_income', 'free_cash_flow', 'operating_margin', 'net_margin', 'roe', 'debt_to_equity', 'pe', 'ev_ebitda', 'dividend_yield']

export default function Report() {
  const { id } = useParams()
  const query = useReport(id)
  if (query.isError) return <><PageHeader title="Research note" /><div className="border border-line bg-panel"><ErrorNote error={query.error} /></div></>
  return (
    <Loaded query={query} height="h-[32rem]">
      {(r) => {
        const { company, analysis } = r.content
        return (
          <article>
            <PageHeader title={r.title} description={`${r.ticker}, written ${moment(r.created_at)}. Price ${money(company.quote.price, 2, company.profile.currency)} at the close on ${day(company.quote.as_of)}.`}
              actions={<>
                <Button variant="outline" asChild><Link to="/reports">All notes</Link></Button>
                <Button variant="outline" onClick={() => window.print()}><Printer />Print</Button>
                <Button variant="outline" onClick={() => api.text(`/reports/${r.id}/markdown`).then((t) => save(`${r.ticker}-research-note.md`, t, 'text/markdown')).catch((e: Error) => toast.error(e.message))}><Download />Download</Button>
              </>} />
            <div className="panes lg:grid-cols-[minmax(0,1fr)_20rem]">
              <div className="px-4 py-5 sm:px-6"><AnalysisView analysis={analysis} /></div>
              <aside className="p-4">
                <h2 className="mb-1 flex items-center justify-between font-semibold">Key figures {r.data_mode === 'demo' && <Badge tone="warn">Simulated</Badge>}</h2>
                <Rows>{KEYS.map((k) => <Row key={k} label={company.metrics[k].label}><MetricValue metric={company.metrics[k]} currency={company.profile.currency} /></Row>)}</Rows>
              </aside>
            </div>
            <SourceNote meta={company.meta}>Figures are saved as of the day the note was written.</SourceNote>
          </article>
        )
      }}
    </Loaded>
  )
}
