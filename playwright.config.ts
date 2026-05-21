import { defineConfig, devices } from '@playwright/test'

/**
 * AURA — Playwright end-to-end test configuration.
 *
 * Run all E2E tests:
 *   pnpm exec playwright test
 *
 * Run a specific file:
 *   pnpm exec playwright test e2e/login.spec.ts
 *
 * Run with UI mode (headed, interactive):
 *   pnpm exec playwright test --ui
 *
 * The tests assume the Vite dev server is running on port 5173 and the
 * Flask API is running on port 5000. Both must be up before running E2E.
 * Adjust baseURL below if your dev setup uses different ports.
 */
export default defineConfig({
  testDir: './e2e',
  timeout: 30_000,
  retries: process.env.CI ? 2 : 0,
  workers: process.env.CI ? 1 : undefined,

  use: {
    baseURL: process.env.E2E_BASE_URL || 'http://localhost:5173',
    // Persist auth state across tests in the same worker
    storageState: 'e2e/.auth/user.json',
    trace: 'on-first-retry',
    screenshot: 'only-on-failure',
  },

  projects: [
    // ── Setup: authenticate once and save storage state ─────────────────────
    {
      name: 'setup',
      testMatch: '**/auth.setup.ts',
      use: { storageState: undefined },
    },

    // ── Chromium (primary) ───────────────────────────────────────────────────
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
      dependencies: ['setup'],
    },
  ],

  // Start the Vite dev server automatically if not already running.
  // Comment this out if you prefer to start it manually.
  webServer: {
    command: 'pnpm dev',
    url: 'http://localhost:5173',
    reuseExistingServer: true,
    timeout: 60_000,
  },
})
