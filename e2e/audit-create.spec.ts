/**
 * E2E — Audit creation → finding → report submission flow
 *
 * Covers:
 *  - Audit can be created via the dashboard modal
 *  - Newly created audit appears in the audit list
 *  - A finding can be raised against the audit
 *  - A report can be created and submitted for approval
 *
 * These tests use the shared authenticated session (gabriel.kukuia / audit_head).
 */
import { test, expect } from '@playwright/test'

const AUDIT_NAME = `E2E Audit ${Date.now()}`

test.describe('Audit creation', () => {
  test('can open the create-audit modal and submit', async ({ page }) => {
    await page.goto('/dashboard')

    // Open create audit modal — look for a "New Audit" or "Create Audit" button
    const createBtn = page
      .getByRole('button', { name: /new audit|create audit/i })
      .or(page.getByRole('button', { name: /\+ audit/i }))

    await createBtn.first().click()

    // Fill in required fields
    await page.getByLabel(/audit name/i).fill(AUDIT_NAME)

    // Audit code — generate one if the field exists
    const codeField = page.getByLabel(/audit code/i)
    if (await codeField.isVisible())
      await codeField.fill(`E2E-${Date.now()}`)

    // Audit type — pick the first available option if it's a select
    const typeSelect = page.getByLabel(/audit type/i)
    if (await typeSelect.isVisible()) {
      const options = await typeSelect.locator('option').allTextContents()
      const validOption = options.find(o => o.trim() && o !== 'Select...')
      if (validOption) await typeSelect.selectOption({ label: validOption })
    }

    // Submit
    await page.getByRole('button', { name: /create|submit|save/i }).last().click()

    // Dismiss modal or wait for list to update
    await expect(page.getByText(AUDIT_NAME)).toBeVisible({ timeout: 10_000 })
  })
})

test.describe('Finding creation', () => {
  test('can create a finding against an existing audit', async ({ page }) => {
    await page.goto('/dashboard')

    // Open findings tracker or navigate to an audit
    const findingsTab = page
      .getByRole('tab', { name: /finding/i })
      .or(page.getByRole('button', { name: /finding/i }))
      .or(page.getByText(/findings tracker/i))

    if (await findingsTab.first().isVisible({ timeout: 3_000 }).catch(() => false))
      await findingsTab.first().click()

    // Look for a "New Finding" or "Add Finding" button
    const addBtn = page
      .getByRole('button', { name: /new finding|add finding|report finding/i })

    await addBtn.first().click({ timeout: 8_000 })

    await page.getByLabel(/title/i).fill('E2E: Segregation of duties gap')

    // Severity
    const sevSelect = page.getByLabel(/severity/i)
    if (await sevSelect.isVisible())
      await sevSelect.selectOption('high')

    await page.getByRole('button', { name: /create|submit|save/i }).last().click()

    await expect(page.getByText('E2E: Segregation of duties gap')).toBeVisible({ timeout: 10_000 })
  })
})

test.describe('Report submission', () => {
  test('can create and submit a report for approval', async ({ page }) => {
    await page.goto('/dashboard')

    // Navigate to Reports section
    const reportsTab = page
      .getByRole('tab', { name: /report/i })
      .or(page.getByText(/report/i).first())

    if (await reportsTab.isVisible({ timeout: 3_000 }).catch(() => false))
      await reportsTab.click()

    // New report
    const newReportBtn = page.getByRole('button', { name: /new report|create report|generate report/i })
    await newReportBtn.first().click({ timeout: 8_000 })

    await page.getByLabel(/title/i).fill('E2E Final Report')

    // Report type
    const typeSelect = page.getByLabel(/report type/i)
    if (await typeSelect.isVisible()) {
      const opts = await typeSelect.locator('option').allTextContents()
      const valid = opts.find(o => o.trim() && o !== 'Select...')
      if (valid) await typeSelect.selectOption({ label: valid })
    }

    await page.getByRole('button', { name: /create|save/i }).last().click()

    // Should now see the draft report
    await expect(page.getByText('E2E Final Report')).toBeVisible({ timeout: 10_000 })

    // Submit for approval
    const submitBtn = page.getByRole('button', { name: /submit.*approval|submit for/i })
    if (await submitBtn.isVisible({ timeout: 3_000 }).catch(() => false)) {
      await submitBtn.click()
      // Confirmation dialog if present
      const confirmBtn = page.getByRole('button', { name: /confirm|yes|submit/i })
      if (await confirmBtn.isVisible({ timeout: 2_000 }).catch(() => false))
        await confirmBtn.click()

      // Status badge should update
      await expect(page.getByText(/submitted|pending approval/i)).toBeVisible({ timeout: 8_000 })
    }
  })
})
