import { ApiError, api, setAccessToken, setSignedOutHandler } from '@/services/api'

const reply = (status: number, body: unknown = {}) => new Response(status === 204 ? null : JSON.stringify(body), { status })

afterEach(() => { vi.unstubAllGlobals(); setAccessToken(null); setSignedOutHandler(() => {}) })

it('refreshes once for parallel requests that all expire, then retries them', async () => {
  const urls: string[] = []
  vi.stubGlobal('fetch', vi.fn(async (url: string, init: RequestInit) => {
    urls.push(url)
    if (url.endsWith('/auth/refresh')) return reply(200, { access_token: 'new', user: {} })
    return new Headers(init.headers).get('Authorization') === 'Bearer new' ? reply(200, { ok: url }) : reply(401)
  }))
  setAccessToken('old')
  await expect(Promise.all([api.get('/a'), api.get('/b')])).resolves.toHaveLength(2)
  expect(urls.filter((u) => u.endsWith('/refresh'))).toHaveLength(1)
})

it('signs out when the session cannot be refreshed', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => reply(401, { error: { code: 'unauthenticated', message: 'Sign in' } })))
  const signedOut = vi.fn()
  setSignedOutHandler(signedOut)
  setAccessToken('old')
  await expect(api.get('/a')).rejects.toMatchObject({ status: 401 })
  expect(signedOut).toHaveBeenCalledOnce()
})

it('passes on server messages and explains lost connections', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => reply(409, { error: { code: 'invalid_ledger', message: 'Only 2 held.' } })))
  await expect(api.post('/a', {})).rejects.toThrow('Only 2 held.')
  vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('x') }))
  const error = await api.get('/a').catch((e: ApiError) => e)
  expect(error).toBeInstanceOf(ApiError)
  expect((error as ApiError).code).toBe('network')
})
