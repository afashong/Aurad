/**
 * Findings Service
 * Handles all audit finding API calls
 */

import { api } from './api';

export type FindingSeverity = 'low' | 'medium' | 'high' | 'critical';
export type FindingStatus = 'open' | 'in_progress' | 'resolved' | 'closed';

export interface Finding {
  id: string;
  auditId: string;
  title: string;
  description?: string;
  severity: FindingSeverity;
  status: FindingStatus;
  category?: string;
  controlReference?: string;
  ownerId?: string;
  ownerName?: string;
  remediationDeadline?: string;
  remediationNotes?: string;
  resolvedAt?: string;
  createdBy: string;
  createdAt: string;
  updatedAt: string;
}

export interface FindingListResponse {
  findings: Finding[];
  total: number;
  page: number;
  limit: number;
}

export interface CreateFindingRequest {
  auditId: string;
  title: string;
  severity: FindingSeverity;
  description?: string;
  category?: string;
  controlReference?: string;
  ownerId?: string;
  remediationDeadline?: string;
  remediationNotes?: string;
}

export interface UpdateFindingRequest {
  title?: string;
  description?: string;
  severity?: FindingSeverity;
  status?: FindingStatus;
  category?: string;
  controlReference?: string;
  ownerId?: string;
  remediationDeadline?: string;
  remediationNotes?: string;
}

export interface FindingFilters {
  auditId?: string;
  severity?: FindingSeverity;
  status?: FindingStatus;
  ownerId?: string;
  page?: number;
  limit?: number;
}

class FindingsService {
  async getFindings(filters: FindingFilters = {}): Promise<FindingListResponse> {
    const params = new URLSearchParams();
    if (filters.auditId) params.set('audit_id', filters.auditId);
    if (filters.severity) params.set('severity', filters.severity);
    if (filters.status) params.set('status', filters.status);
    if (filters.ownerId) params.set('owner_id', filters.ownerId);
    if (filters.page) params.set('page', String(filters.page));
    if (filters.limit) params.set('limit', String(filters.limit));

    const query = params.toString() ? `?${params}` : '';
    const response = await api.get<FindingListResponse>(`/findings${query}`);
    return response.data;
  }

  async getFinding(id: string): Promise<Finding> {
    const response = await api.get<Finding>(`/findings/${id}`);
    return response.data;
  }

  async create(data: CreateFindingRequest): Promise<Finding> {
    const response = await api.post<Finding>('/findings', data);
    return response.data;
  }

  async update(id: string, data: UpdateFindingRequest): Promise<Finding> {
    const response = await api.put<Finding>(`/findings/${id}`, data);
    return response.data;
  }

  async resolve(id: string): Promise<Finding> {
    const response = await api.post<Finding>(`/findings/${id}/resolve`, {});
    return response.data;
  }

  async close(id: string): Promise<Finding> {
    const response = await api.post<Finding>(`/findings/${id}/close`, {});
    return response.data;
  }

  async delete(id: string): Promise<void> {
    await api.delete(`/findings/${id}`);
  }
}

export const findingsService = new FindingsService();
