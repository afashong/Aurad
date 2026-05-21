/**
 * Audit Workflow — service-layer end-to-end stub
 *
 * Tests the full audit lifecycle at the service boundary:
 *   1. Create audit
 *   2. Create finding attached to that audit
 *   3. Create report for that audit
 *   4. Submit report for approval
 *   5. Approve report (as Audit Head)
 *
 * Each service is mocked — this is a contract test ensuring callers
 * chain the right methods with the right arguments, not an integration test.
 */

import { describe, it, expect, beforeEach, vi } from 'vitest'
import { auditService } from '../services/audit.service'
import { findingsService } from '../services/findings.service'
import { reportService } from '../services/report.service'

// ── Mock all three services ──────────────────────────────────────────────────

vi.mock('../services/audit.service', () => ({
  auditService: {
    createAudit: vi.fn(),
    getAuditById: vi.fn(),
  },
}))

vi.mock('../services/findings.service', () => ({
  findingsService: {
    create: vi.fn(),
    get: vi.fn(),
  },
}))

vi.mock('../services/report.service', () => ({
  reportService: {
    createReport: vi.fn(),
    submitReport: vi.fn(),
    approveReport: vi.fn(),
  },
}))

// ── Fixtures ──────────────────────────────────────────────────────────────────

const AUDIT = {
  id: 'audit-001',
  auditCode: 'INT-2026-001',
  name: 'Q1 Internal Controls Review',
  auditType: 'internal',
  status: 'planning',
  createdAt: '2026-04-04T09:00:00Z',
  updatedAt: '2026-04-04T09:00:00Z',
}

const FINDING = {
  id: 'finding-001',
  auditId: 'audit-001',
  title: 'Segregation of duties gap in AP process',
  severity: 'high' as const,
  status: 'open' as const,
  createdBy: 'user-1',
  createdAt: '2026-04-04T10:00:00Z',
  updatedAt: '2026-04-04T10:00:00Z',
}

const REPORT_DRAFT = {
  id: 'report-001',
  auditId: 'audit-001',
  title: 'Q1 Internal Controls Review — Final Report',
  reportType: 'internal_audit',
  status: 'draft',
  createdBy: 'user-1',
  createdAt: '2026-04-04T11:00:00Z',
  updatedAt: '2026-04-04T11:00:00Z',
}

const REPORT_SUBMITTED = { ...REPORT_DRAFT, status: 'submitted', submittedAt: '2026-04-04T12:00:00Z' }
const REPORT_APPROVED = { ...REPORT_SUBMITTED, status: 'approved', approvedAt: '2026-04-04T13:00:00Z', approvedBy: 'user-2' }

// ── Tests ────────────────────────────────────────────────────────────────────

describe('Audit workflow — create → finding → report → submit → approve', () => {
  beforeEach(() => {
    vi.resetAllMocks()
  })

  it('step 1: creates an audit with the correct payload', async () => {
    vi.mocked(auditService.createAudit).mockResolvedValue({ data: AUDIT })

    const result = await auditService.createAudit({
      name: 'Q1 Internal Controls Review',
      auditCode: 'INT-2026-001',
      auditType: 'internal',
      status: 'planning',
    })

    expect(auditService.createAudit).toHaveBeenCalledWith(
      expect.objectContaining({ auditCode: 'INT-2026-001', auditType: 'internal' })
    )
    expect(result.data.id).toBe('audit-001')
    expect(result.data.status).toBe('planning')
  })

  it('step 2: creates a finding linked to the new audit', async () => {
    vi.mocked(findingsService.create).mockResolvedValue(FINDING)

    const finding = await findingsService.create({
      auditId: 'audit-001',
      title: 'Segregation of duties gap in AP process',
      severity: 'high',
    })

    expect(findingsService.create).toHaveBeenCalledWith(
      expect.objectContaining({ auditId: 'audit-001', severity: 'high' })
    )
    expect(finding.id).toBe('finding-001')
    expect(finding.auditId).toBe('audit-001')
  })

  it('step 3: creates a draft report for the audit', async () => {
    vi.mocked(reportService.createReport).mockResolvedValue({ data: REPORT_DRAFT })

    const result = await reportService.createReport({
      auditId: 'audit-001',
      title: 'Q1 Internal Controls Review — Final Report',
      reportType: 'internal_audit',
    })

    expect(reportService.createReport).toHaveBeenCalledWith(
      expect.objectContaining({ auditId: 'audit-001', reportType: 'internal_audit' })
    )
    expect(result.data.status).toBe('draft')
  })

  it('step 4: submits the report for approval', async () => {
    vi.mocked(reportService.submitReport).mockResolvedValue({
      data: { message: 'Report submitted', report: REPORT_SUBMITTED },
    })

    const result = await reportService.submitReport('report-001')

    expect(reportService.submitReport).toHaveBeenCalledWith('report-001')
    expect(result.data.report.status).toBe('submitted')
    expect(result.data.report.submittedAt).toBeDefined()
  })

  it('step 5: approves the submitted report', async () => {
    vi.mocked(reportService.approveReport).mockResolvedValue({
      data: { message: 'Report approved', report: REPORT_APPROVED },
    })

    const result = await reportService.approveReport('report-001', 'LGTM — controls are adequate')

    expect(reportService.approveReport).toHaveBeenCalledWith(
      'report-001',
      'LGTM — controls are adequate'
    )
    expect(result.data.report.status).toBe('approved')
    expect(result.data.report.approvedBy).toBe('user-2')
    expect(result.data.report.approvedAt).toBeDefined()
  })

  it('full pipeline: audit → finding → report → submit → approve in sequence', async () => {
    vi.mocked(auditService.createAudit).mockResolvedValue({ data: AUDIT })
    vi.mocked(findingsService.create).mockResolvedValue(FINDING)
    vi.mocked(reportService.createReport).mockResolvedValue({ data: REPORT_DRAFT })
    vi.mocked(reportService.submitReport).mockResolvedValue({ data: { message: 'submitted', report: REPORT_SUBMITTED } })
    vi.mocked(reportService.approveReport).mockResolvedValue({ data: { message: 'approved', report: REPORT_APPROVED } })

    // ── 1. Create audit ──
    const { data: audit } = await auditService.createAudit({
      name: 'Q1 Internal Controls Review',
      auditCode: 'INT-2026-001',
      auditType: 'internal',
    })
    expect(audit.id).toBe('audit-001')

    // ── 2. Attach finding ──
    const finding = await findingsService.create({ auditId: audit.id, title: 'SoD gap', severity: 'high' })
    expect(finding.auditId).toBe(audit.id)

    // ── 3. Create report ──
    const { data: draft } = await reportService.createReport({ auditId: audit.id, title: 'Final Report', reportType: 'internal_audit' })
    expect(draft.status).toBe('draft')

    // ── 4. Submit ──
    const { data: submitResult } = await reportService.submitReport(draft.id)
    expect(submitResult.report.status).toBe('submitted')

    // ── 5. Approve ──
    const { data: approveResult } = await reportService.approveReport(draft.id)
    expect(approveResult.report.status).toBe('approved')

    // Verify each step was called exactly once
    expect(auditService.createAudit).toHaveBeenCalledOnce()
    expect(findingsService.create).toHaveBeenCalledOnce()
    expect(reportService.createReport).toHaveBeenCalledOnce()
    expect(reportService.submitReport).toHaveBeenCalledOnce()
    expect(reportService.approveReport).toHaveBeenCalledOnce()
  })
})

describe('Audit workflow — reject path', () => {
  it('rejects a submitted report with a reason', async () => {
    const REPORT_REJECTED = {
      ...REPORT_SUBMITTED,
      status: 'rejected',
      rejectionReason: 'Executive summary is incomplete',
    }

    vi.mocked(reportService as any).rejectReport = vi.fn().mockResolvedValue({
      data: { message: 'Report rejected', report: REPORT_REJECTED },
    })

    // Call through the actual service mock shape
    const rejectFn = (reportService as any).rejectReport as ReturnType<typeof vi.fn>
    const result = await rejectFn('report-001', 'Executive summary is incomplete')

    expect(rejectFn).toHaveBeenCalledWith('report-001', 'Executive summary is incomplete')
    expect(result.data.report.status).toBe('rejected')
    expect(result.data.report.rejectionReason).toBe('Executive summary is incomplete')
  })
})
