/**
 * TwoFactorSettings — unit tests
 *
 * Covers:
 *  - Setup flow: clicking "Enable 2FA" calls POST /2fa/setup, shows QR + secret
 *  - Verify flow: entering a 6-digit code calls POST /2fa/verify-setup, shows backup codes
 *  - Bad code guard: verify button disabled when code < 6 digits
 *  - Disable flow: entering password calls POST /2fa/disable, returns to idle
 *  - Disable guard: "Enter your password" error when password is empty
 *  - Setup API error: error message rendered on non-ok response
 *  - Verify API error: error message rendered on non-ok response
 */

import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, screen, act, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { TwoFactorSettings } from '../app/components/dashboard/TwoFactorSettings'
import { UserRole } from '../types/auth'

// ── Mock useAuth ─────────────────────────────────────────────────────────────
vi.mock('../contexts/AuthContext', () => ({
  useAuth: vi.fn(),
}))

// Mock getAccessToken (used by apiFetch inside the component)
vi.mock('../services/api', () => ({
  getAccessToken: vi.fn().mockReturnValue('mock-access-token'),
}))

// Mock authService (used by ChangePasswordCard — not under test here)
vi.mock('../services', () => ({
  authService: {
    changePassword: vi.fn(),
  },
}))

import { useAuth } from '../contexts/AuthContext'

// ── Fixtures ─────────────────────────────────────────────────────────────────

const BASE_USER = {
  id: 'user-1',
  username: 'j.doe',
  email: 'j.doe@ecobank.com',
  firstName: 'Jane',
  lastName: 'Doe',
  role: UserRole.AUDITOR,
  isActive: true,
  totpEnabled: false,
}

const BASE_CTX = {
  user: BASE_USER,
  isAuthenticated: true,
  isLoading: false,
  role: UserRole.AUDITOR,
  permissions: {},
  login: vi.fn(),
  logout: vi.fn(),
  hasPermission: vi.fn().mockReturnValue(false),
  hasRole: vi.fn().mockReturnValue(false),
  completeOnboarding: vi.fn(),
}

// ── Helper: build a fetch Response ───────────────────────────────────────────

function mockFetchOk(body: object): Response {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { 'Content-Type': 'application/json' },
  })
}

function mockFetchError(body: object, status = 400): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

// ── Tests ────────────────────────────────────────────────────────────────────

describe('TwoFactorSettings — setup flow', () => {
  beforeEach(() => {
    vi.mocked(useAuth).mockReturnValue(BASE_CTX as any)
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('shows "Enable 2FA" button when TOTP is disabled', () => {
    render(<TwoFactorSettings />)
    expect(screen.getByRole('button', { name: /enable 2fa/i })).toBeInTheDocument()
  })

  it('calls POST /2fa/setup and renders QR code + secret on success', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      mockFetchOk({
        qr_code: 'data:image/png;base64,abc123',
        secret: 'JBSWY3DPEHPK3PXP',
      })
    )

    render(<TwoFactorSettings />)
    await userEvent.click(screen.getByRole('button', { name: /enable 2fa/i }))

    await waitFor(() => expect(screen.getByAltText('TOTP QR Code')).toBeInTheDocument())

    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringContaining('/2fa/setup'),
      expect.objectContaining({ method: 'POST' })
    )
    expect(screen.getByText('JBSWY3DPEHPK3PXP')).toBeInTheDocument()
    expect(screen.getByPlaceholderText('000000')).toBeInTheDocument()
  })

  it('shows error message in idle step when setup API returns non-ok', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      mockFetchError({ error: 'Server error' }, 500)
    )

    render(<TwoFactorSettings />)
    await userEvent.click(screen.getByRole('button', { name: /enable 2fa/i }))

    // Error is now rendered inside the idle step
    await waitFor(() => expect(screen.getByText('Server error')).toBeInTheDocument())
    // QR code must NOT appear — step stays idle
    expect(screen.queryByAltText('TOTP QR Code')).toBeNull()
  })
})

describe('TwoFactorSettings — verify flow', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('calls POST /2fa/verify-setup and shows backup codes on success', async () => {
    vi.mocked(useAuth).mockReturnValue(BASE_CTX as any)

    // First call: setup; second call: verify
    const fetchSpy = vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(mockFetchOk({ qr_code: 'data:image/png;base64,x', secret: 'SECRET' }))
      .mockResolvedValueOnce(mockFetchOk({ backup_codes: ['aaaa-1111', 'bbbb-2222', 'cccc-3333', 'dddd-4444', 'eeee-5555', 'ffff-6666', 'gggg-7777', 'hhhh-8888'] }))

    render(<TwoFactorSettings />)

    // Open setup step
    await userEvent.click(screen.getByRole('button', { name: /enable 2fa/i }))
    await waitFor(() => expect(screen.getByPlaceholderText('000000')).toBeInTheDocument())

    // Enter 6-digit code
    await userEvent.type(screen.getByPlaceholderText('000000'), '123456')

    // Verify button should now be enabled
    const verifyBtn = screen.getByRole('button', { name: /verify & activate/i })
    expect(verifyBtn).not.toBeDisabled()
    await userEvent.click(verifyBtn)

    await waitFor(() => expect(screen.getByText('2FA enabled successfully!')).toBeInTheDocument())

    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringContaining('/2fa/verify-setup'),
      expect.objectContaining({ method: 'POST', body: JSON.stringify({ code: '123456' }) })
    )
    expect(screen.getByText('aaaa-1111')).toBeInTheDocument()
    expect(screen.getByText('hhhh-8888')).toBeInTheDocument()
  })

  it('verify button is disabled when code has fewer than 6 digits', async () => {
    vi.mocked(useAuth).mockReturnValue(BASE_CTX as any)

    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      mockFetchOk({ qr_code: 'data:image/png;base64,x', secret: 'SECRET' })
    )

    render(<TwoFactorSettings />)
    await userEvent.click(screen.getByRole('button', { name: /enable 2fa/i }))
    await waitFor(() => expect(screen.getByPlaceholderText('000000')).toBeInTheDocument())

    await userEvent.type(screen.getByPlaceholderText('000000'), '123')

    expect(screen.getByRole('button', { name: /verify & activate/i })).toBeDisabled()
  })

  it('shows an error message when verify-setup API returns non-ok', async () => {
    vi.mocked(useAuth).mockReturnValue(BASE_CTX as any)

    vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(mockFetchOk({ qr_code: 'data:image/png;base64,x', secret: 'SEC' }))
      .mockResolvedValueOnce(mockFetchError({ error: 'Invalid TOTP code' }, 400))

    render(<TwoFactorSettings />)
    await userEvent.click(screen.getByRole('button', { name: /enable 2fa/i }))
    await waitFor(() => expect(screen.getByPlaceholderText('000000')).toBeInTheDocument())

    await userEvent.type(screen.getByPlaceholderText('000000'), '999999')
    await userEvent.click(screen.getByRole('button', { name: /verify & activate/i }))

    await waitFor(() => expect(screen.getByText('Invalid TOTP code')).toBeInTheDocument())
  })
})

describe('TwoFactorSettings — disable flow', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('shows "Disable 2FA" button when TOTP is already enabled', () => {
    vi.mocked(useAuth).mockReturnValue({
      ...BASE_CTX,
      user: { ...BASE_USER, totpEnabled: true },
    } as any)

    render(<TwoFactorSettings />)
    expect(screen.getByRole('button', { name: /disable 2fa/i })).toBeInTheDocument()
  })

  it('calls POST /2fa/disable with password and returns to idle on success', async () => {
    vi.mocked(useAuth).mockReturnValue({
      ...BASE_CTX,
      user: { ...BASE_USER, totpEnabled: true },
    } as any)

    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      mockFetchOk({ message: '2FA disabled' })
    )

    render(<TwoFactorSettings />)
    await userEvent.click(screen.getByRole('button', { name: /disable 2fa/i }))

    // Password prompt should appear
    const passwordInput = screen.getByPlaceholderText('Your password')
    await userEvent.type(passwordInput, 'MySecret1!')

    await userEvent.click(screen.getByRole('button', { name: /confirm disable/i }))

    await waitFor(() => expect(screen.getByRole('button', { name: /enable 2fa/i })).toBeInTheDocument())

    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringContaining('/2fa/disable'),
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ password: 'MySecret1!' }),
      })
    )
  })

  it('shows inline error when Confirm Disable is clicked with empty password', async () => {
    vi.mocked(useAuth).mockReturnValue({
      ...BASE_CTX,
      user: { ...BASE_USER, totpEnabled: true },
    } as any)

    render(<TwoFactorSettings />)
    await userEvent.click(screen.getByRole('button', { name: /disable 2fa/i }))
    await userEvent.click(screen.getByRole('button', { name: /confirm disable/i }))

    expect(screen.getByText('Enter your password')).toBeInTheDocument()
  })
})
