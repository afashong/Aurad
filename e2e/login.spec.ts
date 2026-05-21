/**
 * E2E — Login & authentication flow
 *
 * Covers:
 *  - Login page renders and has required fields
 *  - Wrong credentials shows an error, stays on login page
 *  - Valid credentials redirect to dashboard or onboarding
 *  - Logout clears session and redirects to login
 */
import { test, expect } from '@playwright/test'

// These tests do NOT use the shared auth state — they test the login flow itself.
test.use({ storageState: { cookies: [], origins: [] } })

test.describe('Login page', () => {
  test('renders username, password fields and sign-in button', async ({ page }) => {
    await page.goto('/login')
    await expect(page.getByLabel(/username/i)).toBeVisible()
    await expect(page.getByLabel(/password/i)).toBeVisible()
    await expect(page.getByRole('button', { name: /sign in|log in/i })).toBeVisible()
  })

  test('shows error on wrong credentials', async ({ page }) => {
    await page.goto('/login')
    await page.getByLabel(/username/i).fill('nobody')
    await page.getByLabel(/password/i).fill('wrongpassword')
    await page.getByRole('button', { name: /sign in|log in/i }).click()

    // Error message should appear; page stays on /login
    await expect(page.getByRole('alert').or(page.locator('[data-testid="login-error"]'))).toBeVisible({ timeout: 8_000 })
    await expect(page).toHaveURL(/\/login/)
  })

  test('valid credentials redirect away from /login', async ({ page }) => {
    await page.goto('/login')
    await page.getByLabel(/username/i).fill('gabriel.kukuia')
    await page.getByLabel(/password/i).fill('DevPass1!')
    await page.getByRole('button', { name: /sign in|log in/i }).click()

    await page.waitForURL(url =>
      !url.pathname.includes('/login'),
      { timeout: 15_000 }
    )
    await expect(page).not.toHaveURL(/\/login/)
  })
})

test.describe('Logout', () => {
  // This spec uses the shared authenticated session
  test.use({ storageState: 'e2e/.auth/user.json' })

  test('logout clears session and redirects to login', async ({ page }) => {
    await page.goto('/dashboard')

    // Find and click logout — look for a button/link with "log out" or "sign out" text
    const logoutTrigger = page
      .getByRole('button', { name: /log.?out|sign.?out/i })
      .or(page.getByRole('link', { name: /log.?out|sign.?out/i }))

    await logoutTrigger.first().click()

    // Should land back on /login
    await page.waitForURL(/\/login/, { timeout: 10_000 })
    await expect(page).toHaveURL(/\/login/)

    // Navigating to /dashboard should redirect back to /login (auth guard)
    await page.goto('/dashboard')
    await expect(page).toHaveURL(/\/login/)
  })
})
