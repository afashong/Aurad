/**
 * Report Service
 * Handles report management and approval workflow
 */

import { api, API_BASE_URL, ApiResponse } from './api';

export interface ReportFinding {
  id: string;
  title: string;
  severity: string;
  status: string;
  description?: string;
}

export interface ReportRecommendation {
  id: string;
  title: string;
  priority: string;
  description?: string;
}

export interface Report {
  id: string;
  title: string;
  reportType: string;
  type?: string;
  status: string;
  auditId: string;
  auditName?: string;
  auditCode?: string;
  createdBy: string;
  submittedBy?: string;
  approvedBy?: string;
  content?: string;
  executiveSummary?: string;
  findings?: ReportFinding[];
  recommendations?: ReportRecommendation[];
  submittedAt?: string;
  submittedOn?: string;
  approvedAt?: string;
  rejectionReason?: string;
  risk?: { low: number; medium: number; high: number; critical: number };
  createdAt: string;
  updatedAt: string;
}

export interface ReportListResponse {
  reports: Report[];
  total: number;
  page: number;
  limit: number;
}

export interface CreateReportRequest {
  auditId: string;
  title: string;
  reportType: string;
  templateId?: string;
  content?: string;
  executiveSummary?: string;
  findings?: ReportFinding[];
  recommendations?: ReportRecommendation[];
  metadata?: Record<string, unknown>;
}

export interface ReportTemplate {
  id: string;
  name: string;
  description: string;
  reportType: string;
  sections: string[];
  auditTypes: string[];
  isDefault: boolean;
  createdBy?: string;
  creatorName?: string;
  createdAt: string;
}

export interface CreateTemplateRequest {
  name: string;
  description?: string;
  reportType?: string;
  sections: string[];
  auditTypes: string[];
}

class ReportService {
  /**
   * Get all reports (role-filtered)
   */
  async getReports(params?: {
    audit_id?: string;
    status?: string;
    page?: number;
    limit?: number;
  }): Promise<ApiResponse<ReportListResponse>> {
    return await api.get<ReportListResponse>('/reports', params);
  }

  /**
   * Get reports pending approval (Audit Head & Super Admin only)
   */
  async getPendingApprovals(): Promise<ApiResponse<{ reports: Report[] }>> {
    return await api.get<{ reports: Report[] }>('/reports/pending-approvals');
  }

  /**
   * Get single report by ID
   */
  async getReportById(reportId: string): Promise<ApiResponse<Report>> {
    return await api.get<Report>(`/reports/${reportId}`);
  }

  /**
   * Create new report
   */
  async createReport(data: CreateReportRequest): Promise<ApiResponse<Report>> {
    return await api.post<Report>('/reports', data);
  }

  /**
   * Update report
   */
  async updateReport(reportId: string, data: Partial<CreateReportRequest>): Promise<ApiResponse<Report>> {
    return await api.put<Report>(`/reports/${reportId}`, data);
  }

  /**
   * Submit report for approval
   */
  async submitReport(reportId: string): Promise<ApiResponse<{ message: string; report: Report }>> {
    return await api.post(`/reports/${reportId}/submit`);
  }

  /**
   * Approve report (Audit Head & Super Admin only)
   */
  async approveReport(reportId: string, comments?: string): Promise<ApiResponse<{ message: string; report: Report }>> {
    return await api.post(`/reports/${reportId}/approve`, { comments });
  }

  /**
   * Reject report (Audit Head & Super Admin only)
   */
  async rejectReport(reportId: string, reason: string): Promise<ApiResponse<{ message: string; report: Report }>> {
    return await api.post(`/reports/${reportId}/reject`, { reason });
  }

  /**
   * Get all report templates (system defaults + custom)
   */
  async getTemplates(): Promise<ApiResponse<{ templates: ReportTemplate[] }>> {
    return await api.get<{ templates: ReportTemplate[] }>('/reports/templates');
  }

  /**
   * Create a custom report template (audit_head / super_admin only)
   */
  async createTemplate(data: CreateTemplateRequest): Promise<ApiResponse<ReportTemplate>> {
    return await api.post<ReportTemplate>('/reports/templates', data);
  }

  /**
   * Delete a custom template
   */
  async deleteTemplate(templateId: string): Promise<ApiResponse<{ message: string }>> {
    return await api.delete<{ message: string }>(`/reports/templates/${templateId}`);
  }

  /**
   * Export report as PDF or DOCX — triggers a browser download.
   */
  async exportReport(reportId: string, format: 'pdf' | 'docx' = 'pdf'): Promise<void> {
    const res = await fetch(
      `${API_BASE_URL}/reports/${reportId}/export?format=${format}`,
      { credentials: 'include' }
    );
    if (!res.ok) {
      const err = await res.json().catch(() => ({ error: 'Export failed' }));
      throw new Error(err.error || 'Export failed');
    }
    const blob = await res.blob();
    const disposition = res.headers.get('content-disposition') || '';
    const match = disposition.match(/filename="?([^"]+)"?/);
    const filename = match ? match[1] : `report.${format}`;
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  }
}

// Export singleton instance
export const reportService = new ReportService();
