import { createContext, useContext } from 'react'
import type { Session, User } from '@/types/api'

export interface Auth {
  user: User | null
  /** loading until the first session check ends; offline when the server did not answer. */
  state: 'loading' | 'ready' | 'offline'
  retry: () => void
  begin: (session: Session) => void
  setUser: (user: User) => void
  signOut: () => Promise<void>
}

export const AuthContext = createContext<Auth | null>(null)

export function useAuth() {
  const auth = useContext(AuthContext)
  if (!auth) throw new Error('useAuth must be used inside AuthProvider')
  return auth
}
