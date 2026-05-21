/**
 * Forma Service
 * ECAP Forma — Excel upload, AI mapping, generation, and email distribution.
 */
import { api, API_BASE_URL, ApiResponse } from './api';

export interface FormaUploadResult {
  jobId: string;
  sourceFilename: string;
  sourceColumns: string[];
  sourceRowCount: number;
  ecapColumns: string[];
}

export interface FormaJob {
  id: string;
  auditId: string | null;
  createdBy: string;
  status:
    | 'uploaded'
    | 'ai_mapping'
    | 'awaiting_review'
    | 'approved'
    | 'generating'
    | 'ready'
    | 'emailed'
    | 'failed';
  sourceFilename: string;
  sourceColumns: string[];
  sourceRowCount: number;
  aiMapping: Record<string, string | null> | null;
  approvedMapping: Record<string, string | null> | null;
  aiConfidence: Record<string, number> | null;
  outputFilename: string | null;
  emailRecipients: string[];
  emailSentAt: string | null;
  error: string | null;
  createdAt: string;
  updatedAt: string;
}

class FormaService {
  /**
   * Upload a source Excel/CSV file and get column headers back.
   */
  async upload(file: File, auditId?: string): Promise<ApiResponse<FormaUploadResult>> {
    return await api.uploadFile<FormaUploadResult>('/forma/upload', file, auditId ? { auditId } : undefined);
  }

  /**
   * Queue the AI mapping task for a job.
   */
  async triggerAiMap(jobId: string): Promise<ApiResponse<{ jobId: string; taskId: string; status: string }>> {
    return await api.post(`/forma/map/${jobId}`);
  }

  /**
   * Submit the human-approved mapping and queue ECAP generation.
   */
  async approveMapping(
    jobId: string,
    mapping: Record<string, string | null>
  ): Promise<ApiResponse<{ jobId: string; taskId: string; status: string }>> {
    return await api.post(`/forma/approve/${jobId}`, { mapping });
  }

  /**
   * Get current state of a FormaJob.
   */
  async getJob(jobId: string): Promise<ApiResponse<FormaJob>> {
    return await api.get<FormaJob>(`/forma/job/${jobId}`);
  }

  /**
   * List FormaJobs (own jobs for auditors, all for audit_head/super_admin).
   */
  async listJobs(params?: { auditId?: string; status?: string; limit?: number }): Promise<ApiResponse<{ jobs: FormaJob[] }>> {
    const qs = new URLSearchParams();
    if (params?.auditId) qs.set('auditId', params.auditId);
    if (params?.status) qs.set('status', params.status);
    if (params?.limit) qs.set('limit', String(params.limit));
    const q = qs.toString();
    return await api.get<{ jobs: FormaJob[] }>(`/forma/jobs${q ? `?${q}` : ''}`);
  }

  /**
   * Get the download URL for a ready job's ECAP file.
   * Call this and use it in an <a> tag / window.open — the endpoint streams the file.
   */
  getDownloadUrl(jobId: string): string {
    return `${API_BASE_URL}/forma/download/${jobId}`;
  }

  /**
   * Send the generated ECAP file by email.
   */
  async sendEmail(
    jobId: string,
    recipients: string[],
    subject?: string
  ): Promise<ApiResponse<{ sent: boolean; recipients: string[]; jobId: string }>> {
    return await api.post(`/forma/email/send/${jobId}`, { recipients, subject });
  }

  /**
   * Check email delivery status for a job.
   */
  async emailStatus(jobId: string): Promise<ApiResponse<{
    jobId: string; sent: boolean; sentAt: string | null;
    recipients: string[]; subject: string | null;
  }>> {
    return await api.get(`/forma/email/status/${jobId}`);
  }

  /**
   * Get the list of standard ECAP target columns from the backend.
   */
  async getEcapColumns(): Promise<ApiResponse<{ columns: string[] }>> {
    return await api.get<{ columns: string[] }>('/forma/ecap-columns');
  }
}

export const formaService = new FormaService();
