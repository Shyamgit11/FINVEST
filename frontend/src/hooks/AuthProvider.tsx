import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { ApiError, api, refreshSession, setAccessToken, setSignedOutHandler } from '@/services/api'
import type { User } from '@/types/api'
import { AuthContext, type Auth } from './useAuth'

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const [user, setUser] = useState<User | null>(null)
  const [state, setState] = useState<Auth['state']>('loading')

  const clear = useCallback(() => {
    setAccessToken(null)
    setUser(null)
    queryClient.clear() // nothing from one account may show in the next
  }, [queryClient])

  const check = useCallback(() => {
    refreshSession()
      .then((session) => { setUser(session?.user ?? null); setState('ready') })
      .catch((error) => setState(error instanceof ApiError && error.status === 429 ? 'ready' : 'offline'))
  }, [])

  useEffect(() => { setSignedOutHandler(clear) }, [clear])
  useEffect(check, [check])

  const value = useMemo<Auth>(() => ({
    user, state, retry: () => { setState('loading'); check() }, setUser,
    begin: (session) => { queryClient.clear(); setAccessToken(session.access_token); setUser(session.user) },
    signOut: async () => { await api.post('/auth/logout').catch(() => {}); clear() },
  }), [user, state, check, clear, queryClient])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
