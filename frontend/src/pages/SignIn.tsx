import { useMutation } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { ClaimMark } from '@/components/ClaimMark'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Field } from '@/components/ui/label'
import { useAuth } from '@/hooks/useAuth'
import { useStatus } from '@/hooks/queries'
import { Logo } from '@/layouts/AppLayout'
import { api } from '@/services/api'
import type { ClaimKind, Session } from '@/types/api'

const EXAMPLE: { kind: ClaimKind; text: string; note: string }[] = [
  { kind: 'fact', text: 'Revenue was $11.82bn in the last twelve months.', note: 'Four quarterly statements' },
  { kind: 'calculation', text: 'Operating margin was 36.5%.', note: 'Operating income / revenue' },
  { kind: 'interpretation', text: 'Overheads are growing more slowly than sales.', note: 'Rests on two margin changes' },
  { kind: 'unverified', text: 'Revenue will reach $20bn next year.', note: 'No source contains this figure' },
]

export function SignIn() {
  const { begin } = useAuth()
  const status = useStatus()
  const [creating, setCreating] = useState(false)
  const session = useMutation({ mutationFn: ({ path, body }: { path: string; body?: object }) => api.post<Session>(`/auth/${path}`, body), onSuccess: begin })

  const submit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const form = Object.fromEntries(new FormData(e.currentTarget))
    session.mutate({ path: creating ? 'register' : 'login', body: form })
  }

  return (
    <div className="grid min-h-dvh lg:grid-cols-[minmax(0,30rem)_1fr]">
      <main className="flex flex-col justify-center border-r border-line bg-panel px-6 py-10 sm:px-12">
        <Logo />
        <h1 className="mt-10 text-2xl font-semibold tracking-tight">{creating ? 'Create an account' : 'Sign in'}</h1>
        {status.data?.guest_access !== false && (
          <div className="mt-6 border-b border-line pb-6">
            <Button className="h-11 w-full text-[15px]" disabled={session.isPending} onClick={() => session.mutate({ path: 'demo' })}>Explore with sample data</Button>
            <p className="mt-2 text-[13px] text-muted">No account needed. You get a private guest workspace that is deleted after 24 hours.</p>
          </div>
        )}
        <form onSubmit={submit} className="mt-6 grid gap-4">
          {creating && <Field id="display_name" label="Name"><Input id="display_name" name="display_name" autoComplete="name" required maxLength={80} /></Field>}
          <Field id="email" label="Email"><Input id="email" name="email" type="email" autoComplete="email" required /></Field>
          <Field id="password" label="Password" hint={creating ? 'At least 10 characters.' : undefined}>
            <Input id="password" name="password" type="password" autoComplete={creating ? 'new-password' : 'current-password'} minLength={creating ? 10 : undefined} required />
          </Field>
          {session.isError && <p role="alert" className="text-down">{session.error.message}</p>}
          <Button type="submit" variant="outline" className="h-10" disabled={session.isPending}>{session.isPending ? 'One moment' : creating ? 'Create account' : 'Sign in'}</Button>
        </form>
        <p className="mt-5 text-soft">
          {creating ? 'Already registered?' : 'New here?'}{' '}
          <Button variant="link" size="bare" onClick={() => { setCreating(!creating); session.reset() }}>{creating ? 'Sign in' : 'Create an account'}</Button>
        </p>
      </main>
      <aside className="hidden flex-col justify-center px-12 py-10 lg:flex xl:px-24">
        <p className="max-w-xl text-4xl leading-[1.15] font-semibold tracking-tight [font-stretch:112%]">Turning financial data into intelligent decisions.</p>
        <p className="mt-5 max-w-lg text-base text-soft">Research companies, measure portfolio risk and question annual reports. Every figure the analyst writes is checked against its sources, and every point is marked for what it is.</p>
        <ul className="mt-10 max-w-xl border-t border-line">
          {EXAMPLE.map((e) => (
            <li key={e.kind} className="grid grid-cols-[auto_1fr] items-baseline gap-x-4 border-b border-line py-3.5">
              <ClaimMark kind={e.kind} />
              <div><p className={e.kind === 'unverified' ? 'text-muted line-through decoration-warn' : ''}>{e.text}</p><p className="text-[13px] text-muted">{e.note}</p></div>
            </li>
          ))}
        </ul>
        <p className="mt-4 text-[13px] text-muted">Example answer about a fictional company.</p>
      </aside>
    </div>
  )
}
