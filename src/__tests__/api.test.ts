import { describe, it, expect, beforeEach } from 'vitest'
import { getAccessToken, setAccessToken } from '../services/api'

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
})
