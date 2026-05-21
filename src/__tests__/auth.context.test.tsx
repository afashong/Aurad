/**
 * AuthContext — unit tests
 *
 * Covers:
 *  - Page-load rehydration: refresh cookie present → verify → user set
 *  - Page-load rehydration: no refresh cookie → stays logged out
 *  - login() success: user and permissions stored
 *  - login() 2FA challenge: returns { requires_2fa: true }, user NOT set
 *  - login() failure: throws, user stays null
 *  - logout(): clears user and permissions
 *  - hasPermission(): exact match on loaded permission matrix
 *  - hasRole(): checks user.role membership
 */

import { describe, it, expect, beforeEach, vi } from 'vitest'
import { render, screen, act, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AuthProvider, useAuth } from '../contexts/AuthContext'
import { UserRole } from '../types/auth'

// ── Mock the authService singleton ──────────────────────────────────────────
vi.mock('../services', () => ({
  authService: {
    refresh: vi.fn(),
    verifyToken: vi.fn(),
    login: vi.fn(),
    logout: vi.fn(),
    getPermissions: vi.fn(),
    completeOnboarding: vi.fn(),
  },
}))

// Import the mocked version so tests can configure return values
import { authService } from '../services'

// ── Fixture data ─────────────────────────────────────────────────────────────

const AUDITOR = {
  id: 'user-1',
  username: 'j.doe',
  email: 'j.doe@ecobank.com',
  firstName: 'Jane',
  lastName: 'Doe',
  role: UserRole.AUDITOR,
  isActive: true,
  totpEnabled: false,
}

const AUDIT_HEAD = { ...AUDITOR, id: 'user-2', role: UserRole.AUDIT_HEAD }

const AUDITOR_PERMISSIONS = {
  audits: ['read_assigned', 'create'],
  findings: ['read', 'create', 'update'],
  reports: ['read', 'create'],
}

// ── Helper: render a component that exposes AuthContext values ───────────────

function TestConsumer({ onReady }: { onReady?: (ctx: ReturnType<typeof useAuth>) => void }) {
  const ctx = useAuth()
  if (ctx.isLoading) return <div data-testid="loading">loading</div>
  onReady?.(ctx)
  return (
    <div>
      <div data-testid="user">{ctx.user?.username ?? 'none'}</div>
      <div data-testid="role">{ctx.role ?? 'none'}</div>
      <div data-testid="authenticated">{String(ctx.isAuthenticated)}</div>
    </div>
  )
}

function renderWithAuth(ui = <TestConsumer />) {
  return render(<AuthProvider>{ui}</AuthProvider>)
}

// ── Tests ────────────────────────────────────────────────────────────────────

describe('AuthContext — page-load rehydration', () => {
  beforeEach(() => {
    vi.resetAllMocks()
  })

  it('rehydrates the user when a valid refresh cookie is present', async () => {
    vi.mocked(authService.refresh).mockResolvedValue({ data: { token: 'access-token' } })
    vi.mocked(authService.verifyToken).mockResolvedValue({ data: { valid: true, user: AUDITOR } })
    vi.mocked(authService.getPermissions).mockResolvedValue({ data: { permissions: AUDITOR_PERMISSIONS } })

    renderWithAuth()

    await waitFor(() => expect(screen.queryByTestId('loading')).toBeNull())

    expect(screen.getByTestId('user').textContent).toBe('j.doe')
    expect(screen.getByTestId('authenticated').textContent).toBe('true')
    expect(authService.refresh).toHaveBeenCalledOnce()
    expect(authService.verifyToken).toHaveBeenCalledOnce()
    expect(authService.getPermissions).toHaveBeenCalledOnce()
  })

  it('stays logged out when the refresh cookie is absent or expired', async () => {
    vi.mocked(authService.refresh).mockResolvedValue({ data: { token: '' } }) // no token
    vi.mocked(authService.verifyToken).mockResolvedValue({ data: { valid: false, user: null } })
    vi.mocked(authService.getPermissions).mockResolvedValue({ data: { permissions: {} } })

    renderWithAuth()

    await waitFor(() => expect(screen.queryByTestId('loading')).toBeNull())

    expect(screen.getByTestId('user').textContent).toBe('none')
    expect(screen.getByTestId('authenticated').textContent).toBe('false')
    expect(authService.verifyToken).not.toHaveBeenCalled()
  })

  it('stays logged out when refresh throws (network error)', async () => {
    vi.mocked(authService.refresh).mockRejectedValue(new Error('Network error'))

    renderWithAuth()

    await waitFor(() => expect(screen.queryByTestId('loading')).toBeNull())

    expect(screen.getByTestId('authenticated').textContent).toBe('false')
  })
})

describe('AuthContext — login', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    // Suppress the initial refresh on mount — not the focus of these tests
    vi.mocked(authService.refresh).mockResolvedValue({ data: { token: '' } })
    vi.mocked(authService.verifyToken).mockResolvedValue({ data: { valid: false, user: null } })
    vi.mocked(authService.getPermissions).mockResolvedValue({ data: { permissions: {} } })
  })

  it('sets user and loads permissions on successful login', async () => {
    vi.mocked(authService.login).mockResolvedValue({ data: { token: 'tok', user: AUDITOR } })
    vi.mocked(authService.getPermissions).mockResolvedValue({ data: { permissions: AUDITOR_PERMISSIONS } })

    let capturedCtx: ReturnType<typeof useAuth> | null = null
    renderWithAuth(<TestConsumer onReady={(ctx) => { capturedCtx = ctx }} />)
    await waitFor(() => expect(screen.queryByTestId('loading')).toBeNull())

    await act(async () => {
      await capturedCtx!.login('j.doe', 'pass')
    })

    expect(screen.getByTestId('user').textContent).toBe('j.doe')
    expect(screen.getByTestId('authenticated').textContent).toBe('true')
    expect(authService.login).toHaveBeenCalledWith('j.doe', 'pass', undefined)
  })

  it('returns { requires_2fa: true } and does NOT set user when TOTP is needed', async () => {
    vi.mocked(authService.login).mockResolvedValue({ data: { requires_2fa: true } })

    let capturedCtx: ReturnType<typeof useAuth> | null = null
    renderWithAuth(<TestConsumer onReady={(ctx) => { capturedCtx = ctx }} />)
    await waitFor(() => expect(screen.queryByTestId('loading')).toBeNull())

    let result: { requires_2fa?: boolean } = {}
    await act(async () => {
      result = await capturedCtx!.login('j.doe', 'pass')
    })

    expect(result.requires_2fa).toBe(true)
    expect(screen.getByTestId('authenticated').textContent).toBe('false')
  })

  it('passes the TOTP code on second login call', async () => {
    vi.mocked(authService.login).mockResolvedValue({ data: { token: 'tok', user: AUDITOR } })
    vi.mocked(authService.getPermissions).mockResolvedValue({ data: { permissions: {} } })

    let capturedCtx: ReturnType<typeof useAuth> | null = null
    renderWithAuth(<TestConsumer onReady={(ctx) => { capturedCtx = ctx }} />)
    await waitFor(() => expect(screen.queryByTestId('loading')).toBeNull())

    await act(async () => {
      await capturedCtx!.login('j.doe', 'pass', '123456')
    })

    expect(authService.login).toHaveBeenCalledWith('j.doe', 'pass', '123456')
  })

  it('throws and leaves user null when the backend returns an error', async () => {
    vi.mocked(authService.login).mockResolvedValue({ error: 'Invalid credentials' })

    let capturedCtx: ReturnType<typeof useAuth> | null = null
    renderWithAuth(<TestConsumer onReady={(ctx) => { capturedCtx = ctx }} />)
    await waitFor(() => expect(screen.queryByTestId('loading')).toBeNull())

    await expect(
      act(async () => { await capturedCtx!.login('j.doe', 'wrong') })
    ).rejects.toThrow('Invalid credentials')

    expect(screen.getByTestId('authenticated').textContent).toBe('false')
  })
})

describe('AuthContext — logout', () => {
  it('clears user and permissions', async () => {
    // Start logged in
    vi.mocked(authService.refresh).mockResolvedValue({ data: { token: 'tok' } })
    vi.mocked(authService.verifyToken).mockResolvedValue({ data: { valid: true, user: AUDITOR } })
    vi.mocked(authService.getPermissions).mockResolvedValue({ data: { permissions: AUDITOR_PERMISSIONS } })
    vi.mocked(authService.logout).mockResolvedValue({})

    let capturedCtx: ReturnType<typeof useAuth> | null = null
    renderWithAuth(<TestConsumer onReady={(ctx) => { capturedCtx = ctx }} />)
    await waitFor(() => expect(screen.getByTestId('user').textContent).toBe('j.doe'))

    await act(async () => { await capturedCtx!.logout() })

    expect(screen.getByTestId('authenticated').textContent).toBe('false')
    expect(screen.getByTestId('user').textContent).toBe('none')
    expect(authService.logout).toHaveBeenCalledOnce()
  })
})

describe('AuthContext — hasPermission', () => {
  beforeEach(() => { vi.resetAllMocks() })

  it('returns true for a permission the user has', async () => {
    vi.mocked(authService.refresh).mockResolvedValue({ data: { token: 'tok' } })
    vi.mocked(authService.verifyToken).mockResolvedValue({ data: { valid: true, user: AUDITOR } })
    vi.mocked(authService.getPermissions).mockResolvedValue({ data: { permissions: AUDITOR_PERMISSIONS } })

    let ctx: ReturnType<typeof useAuth> | null = null
    renderWithAuth(<TestConsumer onReady={(c) => { ctx = c }} />)
    await waitFor(() => expect(screen.queryByTestId('loading')).toBeNull())

    expect(ctx!.hasPermission('audits', 'read_assigned')).toBe(true)
    expect(ctx!.hasPermission('findings', 'create')).toBe(true)
  })

  it('returns false for a permission the user does not have', async () => {
    vi.mocked(authService.refresh).mockResolvedValue({ data: { token: 'tok' } })
    vi.mocked(authService.verifyToken).mockResolvedValue({ data: { valid: true, user: AUDITOR } })
    vi.mocked(authService.getPermissions).mockResolvedValue({ data: { permissions: AUDITOR_PERMISSIONS } })

    let ctx: ReturnType<typeof useAuth> | null = null
    renderWithAuth(<TestConsumer onReady={(c) => { ctx = c }} />)
    await waitFor(() => expect(screen.queryByTestId('loading')).toBeNull())

    expect(ctx!.hasPermission('users', 'manage')).toBe(false)
    expect(ctx!.hasPermission('system', 'configure')).toBe(false)
  })

  it('returns false for any permission when user is not authenticated', async () => {
    vi.mocked(authService.refresh).mockResolvedValue({ data: { token: '' } })

    let ctx: ReturnType<typeof useAuth> | null = null
    renderWithAuth(<TestConsumer onReady={(c) => { ctx = c }} />)
    await waitFor(() => expect(screen.queryByTestId('loading')).toBeNull())

    expect(ctx!.hasPermission('audits', 'read_assigned')).toBe(false)
  })
})

describe('AuthContext — hasRole', () => {
  beforeEach(() => { vi.resetAllMocks() })

  it('returns true when user role is in the allowed list', async () => {
    vi.mocked(authService.refresh).mockResolvedValue({ data: { token: 'tok' } })
    vi.mocked(authService.verifyToken).mockResolvedValue({ data: { valid: true, user: AUDIT_HEAD } })
    vi.mocked(authService.getPermissions).mockResolvedValue({ data: { permissions: {} } })

    let ctx: ReturnType<typeof useAuth> | null = null
    renderWithAuth(<TestConsumer onReady={(c) => { ctx = c }} />)
    await waitFor(() => expect(screen.queryByTestId('loading')).toBeNull())

    expect(ctx!.hasRole([UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN])).toBe(true)
    expect(ctx!.hasRole([UserRole.AUDITOR])).toBe(false)
  })
})
