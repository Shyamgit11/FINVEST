/** HTTP client. The access token lives in memory only; the refresh token is an httpOnly cookie. */
import type { Session } from '@/types/api'

const BASE = `${(import.meta.env.VITE_API_URL ?? '').replace(/\/$/, '')}/api/v1`

export class ApiError extends Error {
  status: number
  code: string
  constructor(status: number, code: string, message: string) {
    super(message)
    this.status = status
    this.code = code
  }
}

let accessToken: string | null = null
let refreshing: Promise<Session | null> | null = null
let onSignedOut: () => void = () => {}

export const setAccessToken = (token: string | null) => { accessToken = token }
export const setSignedOutHandler = (handler: () => void) => { onSignedOut = handler }

async function send(path: string, init: RequestInit): Promise<Response> {
  const headers = new Headers(init.headers)
  if (accessToken) headers.set('Authorization', `Bearer ${accessToken}`)
  if (typeof init.body === 'string') headers.set('Content-Type', 'application/json')
  if (import.meta.env.MODE === 'demo') return (await import('@/demo/server')).answer(path, init)
  try {
    return await fetch(`${BASE}${path}`, { ...init, headers, credentials: 'include' })
  } catch (error) {
    if (init.signal?.aborted) throw error
    throw new ApiError(0, 'network', 'The server cannot be reached. Check your connection and try again.')
  }
}

async function toError(response: Response): Promise<ApiError> {
  const body = await response.json().catch(() => null)
  return new ApiError(
    response.status,
    body?.error?.code ?? 'unknown',
    body?.error?.message ?? 'The server is not responding properly. Try again in a moment.',
  )
}

/** One refresh at a time: parallel requests that all get a 401 share it. */
export function refreshSession(): Promise<Session | null> {
  refreshing ??= (async () => {
    try {
      const response = await send('/auth/refresh', { method: 'POST' })
      if (response.status === 401) {
        await response.body?.cancel() // an unread body keeps the connection open
        accessToken = null
        return null
      }
      if (!response.ok) throw await toError(response)
      const session: Session = await response.json()
      accessToken = session.access_token
      return session
    } finally {
      refreshing = null
    }
  })()
  return refreshing
}

async function request(path: string, init: RequestInit = {}): Promise<Response> {
  let response = await send(path, init)
  if (response.status === 401 && accessToken && !path.startsWith('/auth/password')) {
    if (await refreshSession()) response = await send(path, init)
    else onSignedOut()
  }
  if (!response.ok) throw await toError(response)
  return response
}

async function json<T>(path: string, method = 'GET', body?: unknown, signal?: AbortSignal): Promise<T> {
  const response = await request(path, { method, signal, body: body === undefined ? undefined : JSON.stringify(body) })
  return response.status === 204 ? (undefined as T) : response.json()
}

export const api = {
  get: <T>(path: string, signal?: AbortSignal) => json<T>(path, 'GET', undefined, signal),
  post: <T>(path: string, body?: unknown, signal?: AbortSignal) => json<T>(path, 'POST', body, signal),
  put: <T>(path: string, body: unknown) => json<T>(path, 'PUT', body),
  patch: <T>(path: string, body: unknown) => json<T>(path, 'PATCH', body),
  delete: (path: string) => json<void>(path, 'DELETE'),
  upload: async <T>(path: string, form: FormData): Promise<T> => (await request(path, { method: 'POST', body: form })).json(),
  text: async (path: string) => (await request(path)).text(),
}
