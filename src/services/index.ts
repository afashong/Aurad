/**
 * Services Index
 * Central export for all API services
 */

export { api, API_BASE_URL } from './api';
export type { ApiResponse } from './api';
export { authService } from './auth.service';
export { auditService } from './audit.service';
export { userService } from './user.service';
export { reportService } from './report.service';
export { integrationService } from './integration.service';
export { aiService } from './ai.service';
export { findingsService } from './findings.service';
export { meetingService } from './meeting.service';
export { prescopingService } from './prescoping.service';
export { activityService } from './activity.service';
export type { ActivityEntry, ActivityFilters, ActivityResponse } from './activity.service';
export type { Finding, FindingListResponse, CreateFindingRequest, UpdateFindingRequest, FindingFilters, FindingSeverity, FindingStatus } from './findings.service';
export type { Meeting, MeetingListResponse, CreateMeetingRequest, Approval, ApprovalCheckResponse, MeetingType, ApprovalStatus, AuditStage } from './meeting.service';
export type { PreScopingAnalysis, RiskHeatmap, RiskPrediction, DiscussionPoint, HistoricalException, GeneratedChecklist } from './prescoping.service';
export type { ChatMessage, ChatContext, AuditContext, ChatResponse, QueryResponse, IngestResult } from './ai.service';

export { documentationService } from './documentation.service';
export type { DocPage, DocPageListResponse, CreateDocPageRequest, UpdateDocPageRequest } from './documentation.service';

// Re-export types
export type { LoginRequest, LoginResponse, OnboardingResponse } from './auth.service';
export type { Audit, AuditListResponse, CreateAuditRequest } from './audit.service';
export type { UserListResponse, CreateUserRequest } from './user.service';
export type { Report, ReportListResponse, CreateReportRequest } from './report.service';
export type { SSOResponse, IntegratedApp } from './integration.service';
