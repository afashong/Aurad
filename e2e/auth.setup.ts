/**
 * Auth setup — runs once before the test suite.
 *
 * Logs in as the default dev admin (gabriel.kukuia / DevPass1! with AUDIT_HEAD
 * role) and saves browser storage state so subsequent specs start authenticated
 * without repeating the login flow.
 *
 * The saved state is written to e2e/.auth/user.json and is gitignored.
 * If the session expires between runs just delete that file.
 */
import { test as setup, expect } from '@playwright/test'
import path from 'path'

const AUTH_FILE = path.join(__dirname, '.auth/user.json')

const E2E_USERNAME = process.env.E2E_USERNAME || 'gabriel.kukuia'
const E2E_PASSWORD = process.env.E2E_PASSWORD || 'DevPass1!'

setup('authenticate', async ({ page }) => {
  await page.goto('/login')

  await page.getByLabel(/username/i).fill(E2E_USERNAME)
  await page.getByLabel(/password/i).fill(E2E_PASSWORD)
  await page.getByRole('button', { name: /sign in|log in/i }).click()

  // Wait until we land on dashboard or onboarding — both are post-login pages
  await page.waitForURL(url =>
    url.pathname.includes('/dashboard') ||
    url.pathname.includes('/onboarding'),
    { timeout: 15_000 }
  )

  await page.context().storageState({ path: AUTH_FILE })
})
