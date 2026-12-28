import { useMutation } from '@tanstack/react-query'
import { useState, type FormEvent, type ReactNode } from 'react'
import { toast } from 'sonner'
import { Loaded, PageHeader, Row, Rows } from '@/components/common'
import { Button } from '@/components/ui/button'
import { ConfirmDialog } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Field } from '@/components/ui/label'
import { Badge } from '@/components/ui/misc'
import { Select } from '@/components/ui/select'
import { useAuth } from '@/hooks/useAuth'
import { useChange, useStatus } from '@/hooks/queries'
import { api } from '@/services/api'
import type { Session, User } from '@/types/api'

function Section({ id, title, description, children }: { id?: string; title: string; description: ReactNode; children: ReactNode }) {
  return (
    <section id={id} className="grid scroll-mt-20 gap-x-10 gap-y-4 px-4 py-6 sm:px-6 lg:grid-cols-[18rem_minmax(0,32rem)]">
      <div><h2 className="font-semibold">{title}</h2><p className="mt-1 text-soft">{description}</p></div><div>{children}</div>
    </section>
  )
}

export default function Settings() {
  const { user, setUser, begin, signOut } = useAuth()
  const status = useStatus()
  const [lookback, setLookback] = useState(String(user?.lookback_days ?? 252))
  const [deleting, setDeleting] = useState(false)
  const update = useChange((body: Partial<User>) => api.patch<User>('/auth/me', body), ['portfolios'])
  const password = useMutation({ mutationFn: (body: object) => api.post<Session>('/auth/password', body), onSuccess: (s) => { begin(s); toast.success('Password changed. Other sessions are signed out.') } })
  const remove = useMutation({ mutationFn: () => api.delete('/auth/me'), onSuccess: signOut, onError: (e) => toast.error(e.message) })
  if (!user) return null

  const apply = (body: Partial<User>) => update.mutate(body, { onSuccess: (u) => { setUser(u); toast.success('Settings saved') }, onError: (e) => toast.error(e.message) })
  const onProfile = (e: FormEvent<HTMLFormElement>) => { e.preventDefault(); apply({ display_name: String(new FormData(e.currentTarget).get('display_name')) }) }
  const onRisk = (e: FormEvent<HTMLFormElement>) => { e.preventDefault(); apply({ risk_free_rate: Number(new FormData(e.currentTarget).get('rate')) / 100, lookback_days: Number(lookback) }) }
  const onPassword = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const form = e.currentTarget
    password.mutate(Object.fromEntries(new FormData(form)), { onSuccess: () => form.reset() })
  }

  return (
    <>
      <PageHeader title="Settings" />
      <div className="divide-y divide-line border border-line bg-panel">
        <Section title="Profile" description={user.is_guest ? 'This is a guest workspace. It is deleted after 24 hours.' : user.email}>
          <form onSubmit={onProfile} className="flex items-end gap-2"><Field id="display_name" label="Name" className="flex-1"><Input id="display_name" name="display_name" defaultValue={user.display_name} required maxLength={80} /></Field><Button type="submit" variant="outline" disabled={update.isPending}>Save name</Button></form>
        </Section>
        <Section title="Risk assumptions" description="Used for Sharpe and Sortino ratios and as the starting window on the risk page.">
          <form onSubmit={onRisk} className="grid gap-4 sm:grid-cols-2">
            <Field id="rate" label="Risk-free rate, % a year" hint="Often the yield on short government bills."><Input id="rate" name="rate" type="number" min="0" max="25" step="0.01" required defaultValue={Number((user.risk_free_rate * 100).toFixed(4))} /></Field>
            <Field id="lookback" label="Default window"><Select id="lookback" value={lookback} onChange={setLookback} options={[{ value: '126', label: '6 months' }, { value: '252', label: '1 year' }, { value: '504', label: '2 years' }, { value: '756', label: '3 years' }]} /></Field>
            <div><Button type="submit" variant="outline" disabled={update.isPending}>Save assumptions</Button></div>
          </form>
        </Section>
        <Section id="data" title="Data and AI connections" description="Set on the server through environment variables, so that keys never reach the browser.">
          <Loaded query={status} height="h-32" className="p-0">
            {(s) => (
              <>
                <Rows>
                  <Row label="Market data"><Badge tone={s.data.mode === 'demo' ? 'warn' : 'up'}>{s.data.mode === 'demo' ? 'Simulated' : 'Live source'}</Badge><span className="mt-1 block font-normal">{s.data.provider}</span></Row>
                  <Row label="AI analyst"><Badge tone={s.ai.mode === 'demo' ? 'warn' : 'up'}>{s.ai.mode === 'demo' ? 'Demo' : 'Connected'}</Badge><span className="mt-1 block font-normal">{s.ai.name}</span></Row>
                  <Row label="Document search">{s.embeddings.mode === 'local' ? 'Local word matching' : s.embeddings.name}</Row>
                  <Row label="Database">{s.database === 'postgresql' ? 'PostgreSQL with pgvector' : 'SQLite'}</Row>
                  <Row label="Cache">{s.cache === 'redis' ? 'Redis' : 'In-process'}</Row>
                </Rows>
                {(s.data.mode === 'demo' || s.ai.mode === 'demo') && (
                  <div className="mt-4 text-[13px] text-soft">
                    <p>To connect real services, set these on the server and restart it:</p>
                    <pre className="mt-2 overflow-x-auto rounded-md bg-page p-3 leading-relaxed">{[s.data.mode === 'demo' && 'DATA_PROVIDER=alphavantage\nALPHA_VANTAGE_API_KEY=your-key', s.ai.mode === 'demo' && 'AI_PROVIDER=anthropic\nANTHROPIC_API_KEY=your-key'].filter(Boolean).join('\n')}</pre>
                  </div>
                )}
              </>
            )}
          </Loaded>
        </Section>
        {!user.is_guest && (
          <Section title="Password" description="Changing it signs out every other session.">
            <form onSubmit={onPassword} className="grid gap-4 sm:grid-cols-2">
              <Field id="current_password" label="Current password"><Input id="current_password" name="current_password" type="password" autoComplete="current-password" required /></Field>
              <Field id="new_password" label="New password" hint="At least 10 characters."><Input id="new_password" name="new_password" type="password" autoComplete="new-password" minLength={10} required /></Field>
              {password.isError && <p role="alert" className="text-down sm:col-span-2">{password.error.message}</p>}
              <div><Button type="submit" variant="outline" disabled={password.isPending}>Change password</Button></div>
            </form>
          </Section>
        )}
        <Section title="Delete account" description="Removes your portfolios, documents, notes and conversations. This cannot be undone.">
          <Button variant="danger" onClick={() => setDeleting(true)}>Delete account</Button>
        </Section>
      </div>
      <ConfirmDialog open={deleting} onOpenChange={setDeleting} title="Delete your account?" description="Everything you saved is removed at once and cannot be recovered." action="Delete account" busy={remove.isPending} onConfirm={() => remove.mutate()} />
    </>
  )
}
