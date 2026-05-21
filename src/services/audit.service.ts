/**
 * Audit Service
 * Handles all audit-related API calls
 */

import { api, ApiResponse } from './api';

export interface Audit {
  id: string;
  auditCode: string;
  code?: string;
  name: string;
  auditType: string;
  status: string;
  phase?: string;
  progress?: number;
  assignedTo?: string;
  createdBy?: string;
  department?: string;
  description?: string;
  objectives?: any;
  scope?: string;
  findingsCount?: number;
  riskLevel?: string;
  risk?: string;
  team?: string[];
  deadline?: string;
  startDate?: string;
  targetCompletionDate?: string;
  actualCompletionDate?: string;
  tags?: string[];
  metadata?: any;
  createdAt?: string;
  updatedAt?: string;
  assignedUser?: any;
  createdByUser?: any;
}

export interface AuditListResponse {
  audits: Audit[];
  total: number;
  page: number;
  limit: number;
}

export interface CreateAuditRequest {
  name: string;
  auditCode: string;
  auditType: string;
  status?: string;
  phase?: string;
  assignedTo?: string;
  department?: string;
  description?: string;
  objectives?: any;
  scope?: string;
  riskLevel?: string;
  startDate?: string;
  targetCompletionDate?: string;
  tags?: string[];
  metadata?: any;
}

class AuditService {
  /**
   * Get all audits (role-filtered)
   */
  async getAudits(params?: {
    type?: string;
    status?: string;
    assigned_to?: string;
    page?: number;
    limit?: number;
  }): Promise<ApiResponse<AuditListResponse>> {
    return await api.get<AuditListResponse>('/audits', params);
  }

  /**
   * Get single audit by ID
   */
  async getAudit(auditId: string): Promise<ApiResponse<Audit>> {
    return await api.get<Audit>(`/audits/${auditId}`);
  }

  /**
   * Create new audit
   */
  async createAudit(data: CreateAuditRequest): Promise<ApiResponse<Audit>> {
    return await api.post<Audit>('/audits', data);
  }

  /**
   * Update audit
   */
  async updateAudit(auditId: string, data: Partial<CreateAuditRequest>): Promise<ApiResponse<Audit>> {
    return await api.put<Audit>(`/audits/${auditId}`, data);
  }

  /**
   * Delete audit (Super Admin only)
   */
  async deleteAudit(auditId: string): Promise<ApiResponse<{ message: string }>> {
    return await api.delete(`/audits/${auditId}`);
  }

  /**
   * Get HR audits (Audit Head & Super Admin only)
   */
  async getHRAudits(): Promise<ApiResponse<{ audits: Audit[] }>> {
    return await api.get<{ audits: Audit[] }>('/audits/hr');
  }

  /**
   * Get Finance audits (Audit Head & Super Admin only)
   */
  async getFinanceAudits(): Promise<ApiResponse<{ audits: Audit[] }>> {
    return await api.get<{ audits: Audit[] }>('/audits/finance');
  }

  /**
   * Get current user's assigned audits
   */
  async getMyAudits(): Promise<ApiResponse<{ audits: Audit[] }>> {
    return await api.get<{ audits: Audit[] }>('/audits/my');
  }
}

// Export singleton instance
export const auditService = new AuditService();
