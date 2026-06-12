import { describe, it, expect, beforeEach } from 'vitest'
import { api, getAccessToken, setAccessToken } from '../services/api'

describe('in-memory token store', () => {
  beforeEach(() => {
    setAccessToken(null)
  })

  it('returns null before any token is set', () => {
    expect(getAccessToken()).toBeNull()
  })

  it('stores and retrieves a token', () => {
    setAccessToken('header.payload.sig')
    expect(getAccessToken()).toBe('header.payload.sig')
  })

  it('clears the token when set to null', () => {
    setAccessToken('some-token')
    setAccessToken(null)
    expect(getAccessToken()).toBeNull()
  })

  it('does not write to localStorage', () => {
    const spy = vi.spyOn(Storage.prototype, 'setItem')
    setAccessToken('should-not-persist')
    expect(spy).not.toHaveBeenCalledWith('aura_token', expect.anything())
    spy.mockRestore()
  })

  it('sends csrf header from the readable csrf cookie', async () => {
    document.cookie = 'aura_csrf=csrf-test-token; path=/'
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { 'content-type': 'application/json' },
      }),
    )

    await api.post('/auth/logout')

    const [, init] = fetchMock.mock.calls[0]
    expect((init?.headers as Record<string, string>)['X-CSRF-Token']).toBe('csrf-test-token')
    fetchMock.mockRestore()
  })
})
