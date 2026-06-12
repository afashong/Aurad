/**
 * Meeting Service
 * Handles meeting minutes, management responses, and approvals
 */

import { api, ApiResponse } from './api';

export type MeetingType = 'pre_scoping' | 'kickoff' | 'comments_discussion' | 'closeout';
export type ApprovalStatus = 'pending' | 'approved' | 'rejected';
export type AuditStage = 
  | 'pre_scoping' 
  | 'pre_engagement' 
  | 'document_request' 
  | 'kickoff' 
  | 'fieldwork' 
  | 'findings' 
  | 'discussions' 
  | 'report' 
  | 'ecap' 
  | 'completed';

export interface Meeting {
  id: string;
  auditId: string;
  meetingType: MeetingType;
  title: string;
  minutes?: string;
  managementResponse?: string;
  responsesJson?: Record<string, unknown>;
  meetingDate?: string;
  createdBy: string;
  createdAt: string;
  updatedAt: string;
}

export interface MeetingListResponse {
  meetings: Meeting[];
}

export interface CreateMeetingRequest {
  audit_id: string;
  meeting_type: MeetingType;
  title: string;
  minutes?: string;
  management_response?: string;
  responses_json?: Record<string, unknown>;
  meeting_date?: string;
}

export interface Approval {
  id: string;
  auditId: string;
  stage: AuditStage;
  approverId: string;
  status: ApprovalStatus;
  comments?: string;
  approvedAt?: string;
  createdAt: string;
}

export interface ApprovalCheckResponse {
  stage: AuditStage;
  hasRequiredApprovals: boolean;
  approverIds: string[];
  auditorApproved: boolean;
  createdByApproved: boolean;
  approvalsRequired: number;
  approvalsReceived: number;
}

export interface MeetingTranscriptionResponse {
  success: boolean;
  transcription?: string;
  duration?: number;
  error?: string;
}

class MeetingService {
  /**
   * List meetings for an audit
   */
  async listMeetings(auditId: string): Promise<ApiResponse<MeetingListResponse>> {
    return await api.get<MeetingListResponse>('/meetings', { audit_id: auditId });
  }

  /**
   * Get single meeting by ID
   */
  async getMeeting(meetingId: string): Promise<ApiResponse<Meeting>> {
    return await api.get<Meeting>(`/meetings/${meetingId}`);
  }

  /**
   * Create a new meeting
   */
  async createMeeting(data: CreateMeetingRequest): Promise<ApiResponse<Meeting>> {
    return await api.post<Meeting>('/meetings', data);
  }

  /**
   * Update a meeting
   */
  async updateMeeting(
    meetingId: string,
    data: Partial<CreateMeetingRequest>
  ): Promise<ApiResponse<Meeting>> {
    return await api.put<Meeting>(`/meetings/${meetingId}`, data);
  }

  /**
   * Delete a meeting
   */
  async deleteMeeting(meetingId: string): Promise<ApiResponse<{ message: string }>> {
    return await api.delete(`/meetings/${meetingId}`);
  }

  /**
   * List meeting types
   */
  async getMeetingTypes(): Promise<ApiResponse<{ meeting_types: MeetingType[] }>> {
    return await api.get<{ meeting_types: MeetingType[] }>('/meetings/types');
  }

  /**
   * Upload meeting audio for transcription.
   */
  async transcribeMeetingAudio(
    meetingId: string,
    file: File
  ): Promise<ApiResponse<MeetingTranscriptionResponse>> {
    const formData = new FormData();
    formData.append('audio', file);
    return await api.uploadFormData<MeetingTranscriptionResponse>(
      `/meetings/${meetingId}/transcribe`,
      formData
    );
  }

  /**
   * List approvals for an audit
   */
  async listApprovals(
    auditId: string,
    stage?: AuditStage
  ): Promise<ApiResponse<{ approvals: Approval[] }>> {
    const params: Record<string, string> = { audit_id: auditId };
    if (stage) params.stage = stage;
    return await api.get<{ approvals: Approval[] }>('/meetings/approvals', params);
  }

  /**
   * Request approval for a stage
   */
  async requestApproval(
    auditId: string,
    stage: AuditStage,
    comments?: string
  ): Promise<ApiResponse<Approval>> {
    return await api.post<Approval>('/meetings/approvals', {
      audit_id: auditId,
      stage,
      comments,
    });
  }

  /**
   * Respond to an approval (approve/reject)
   */
  async respondToApproval(
    approvalId: string,
    action: 'approve' | 'reject',
    comments?: string
  ): Promise<ApiResponse<Approval>> {
    return await api.post<Approval>(`/meetings/approvals/${approvalId}`, {
      action,
      comments,
    });
  }

  /**
   * Check if a stage has required dual approvals
   */
  async checkStageApproval(
    auditId: string,
    stage: AuditStage
  ): Promise<ApiResponse<ApprovalCheckResponse>> {
    return await api.get<ApprovalCheckResponse>(
      `/meetings/approvals/check/${auditId}/${stage}`
    );
  }

  /**
   * List all audit stages
   */
  async getStages(): Promise<ApiResponse<{ stages: AuditStage[] }>> {
    return await api.get<{ stages: AuditStage[] }>('/meetings/approvals/stages');
  }
}

// Export singleton instance
export const meetingService = new MeetingService();
