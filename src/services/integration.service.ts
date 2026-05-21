/**
 * Integration Service
 * Handles SSO and data exchange with external applications
 */

import { api, ApiResponse } from './api';

export interface SSOResponse {
  ssoToken: string;
  targetUrl: string;
  expiresIn: number;
  app: string;
  appName: string;
}

export interface IntegratedApp {
  id: string;
  name: string;
  fullName: string;
  description: string;
  icon: string;
  url: string;
  available: boolean;
  ssoEndpoint: string;
}

export interface ARatConnectionStatus {
  connected: boolean;
  message: string;
}

export interface ARatRiskAssessment {
  success: boolean;
  assessment?: {
    riskLevel: string;
    score: number;
    factors: Array<{ factor: string; weight: number; score: number }>;
    recommendations: string[];
    lastUpdated: string;
  };
  error?: string;
}

export interface ARatSyncResult {
  success: boolean;
  riskAssessment?: any;
  recommendations?: string[];
  message?: string;
  error?: string;
}

export interface AuditPlanEntry {
  auditCode: string;
  name: string;
  auditType: string;
  department: string;
  assignedTo: string;
  startDate: string;
  endDate: string;
  riskLevel: string;
  status: string;
  estimatedHours: number;
}

export interface AuditPlan {
  id: string;
  year: number;
  audits: AuditPlanEntry[];
  totalAudits: number;
  totalEstimatedHours: number;
  fetchedAt: string | null;
  updatedAt: string | null;
}

export interface AuditPlanResult {
  success: boolean;
  plan?: AuditPlan;
  cached?: boolean;
  warning?: string;
  error?: string;
}

export interface CapacityRecord {
  id: string;
  userId: string;
  year: number;
  month: number;
  availableHours: number;
  allocatedHours: number;
  utilisation: number;
  syncedAt: string | null;
}

export interface CapacityResult {
  success: boolean;
  capacity: CapacityRecord[];
  cached: boolean;
}

export interface ARatRecommendations {
  success: boolean;
  recommendations?: Array<{
    userId: string;
    name: string;
    matchScore: number;
    skills: string[];
    availability: string;
  }>;
  error?: string;
}

class IntegrationService {
  /**
   * Get ADERM SSO token and URL
   */
  async getADERMSSO(params?: {
    auditId?: string;
    redirectUrl?: string;
  }): Promise<ApiResponse<SSOResponse>> {
    return await api.post<SSOResponse>('/integrations/aderm/sso', params);
  }

  /**
   * Get PreRat SSO token and URL
   */
  async getPreRatSSO(params?: {
    auditId?: string;
    assessmentType?: string;
  }): Promise<ApiResponse<SSOResponse>> {
    return await api.post<SSOResponse>('/integrations/prerat/sso', params);
  }

  /**
   * Get ARat SSO token and URL
   */
  async getARatSSO(params?: {
    auditId?: string;
    riskCategory?: string;
  }): Promise<ApiResponse<SSOResponse>> {
    return await api.post<SSOResponse>('/integrations/arat/sso', params);
  }

  /**
   * Get Forma SSO token and URL
   */
  async getFormaSSO(params?: {
    auditId?: string;
    templateId?: string;
    reportId?: string;
  }): Promise<ApiResponse<SSOResponse>> {
    return await api.post<SSOResponse>('/integrations/forma/sso', params);
  }

  /**
   * Get list of all integrated applications
   */
  async getIntegratedApps(): Promise<ApiResponse<{ apps: IntegratedApp[] }>> {
    return await api.get<{ apps: IntegratedApp[] }>('/integrations/apps');
  }

  /**
   * Open external app with SSO. Falls back to direct env URL on SSO failure.
   */
  async openExternalApp(
    appId: 'aderm' | 'prerat' | 'arat' | 'forma',
    params?: Record<string, any>
  ): Promise<void> {
    const fallbackUrls: Record<string, string> = {
      aderm: import.meta.env.VITE_ADERM_URL || '',
      prerat: import.meta.env.VITE_PRERAT_URL || '',
      arat: import.meta.env.VITE_ARAT_URL || '',
      forma: import.meta.env.VITE_FORMA_URL || '',
    };

    try {
      let response: ApiResponse<SSOResponse>;

      switch (appId) {
        case 'aderm':
          response = await this.getADERMSSO(params);
          break;
        case 'prerat':
          response = await this.getPreRatSSO(params);
          break;
        case 'arat':
          response = await this.getARatSSO(params);
          break;
        case 'forma':
          response = await this.getFormaSSO(params);
          break;
        default:
          throw new Error('Unknown application');
      }

      if (response.data?.targetUrl) {
        window.open(response.data.targetUrl, '_blank', 'noopener,noreferrer');
      } else {
        throw new Error(response.error || 'No target URL returned');
      }
    } catch (error) {
      // SSO failed — fall back to direct URL if configured
      const fallback = fallbackUrls[appId];
      if (fallback) {
        console.warn(`SSO failed for ${appId}, falling back to direct URL:`, error);
        window.open(fallback, '_blank', 'noopener,noreferrer');
      } else {
        console.error(`Failed to open ${appId}:`, error);
        throw error;
      }
    }
  }

  // ── ARat data methods ──────────────────────────────────────────────────────

  /**
   * Test ARat connection
   */
  async testARatConnection(): Promise<ApiResponse<ARatConnectionStatus>> {
    return await api.get<ARatConnectionStatus>('/integrations/arat/connection');
  }

  /**
   * Sync audit to ARat and retrieve risk assessment
   */
  async syncAuditToARat(auditId: string): Promise<ApiResponse<ARatSyncResult>> {
    return await api.post<ARatSyncResult>(`/integrations/arat/sync/${auditId}`);
  }

  /**
   * Fetch current risk assessment from ARat for an audit
   */
  async getARatRiskAssessment(auditId: string): Promise<ApiResponse<ARatRiskAssessment>> {
    return await api.get<ARatRiskAssessment>(`/integrations/arat/risk-assessment/${auditId}`);
  }

  /**
   * Get auditor recommendations from ARat
   */
  async getARatRecommendations(
    auditType: string,
    department: string
  ): Promise<ApiResponse<ARatRecommendations>> {
    return await api.get<ARatRecommendations>(
      `/integrations/arat/recommendations?auditType=${encodeURIComponent(auditType)}&department=${encodeURIComponent(department)}`
    );
  }

  /**
   * Notify ARat that an audit has been completed
   */
  async notifyARatCompletion(auditId: string): Promise<ApiResponse<{ success: boolean; message?: string }>> {
    return await api.post<{ success: boolean; message?: string }>(
      `/integrations/arat/notify-completion/${auditId}`
    );
  }

  /**
   * Fetch annual audit plan from ARat (cached locally)
   */
  async getAuditPlan(year: number): Promise<ApiResponse<AuditPlanResult>> {
    return await api.get<AuditPlanResult>(`/integrations/arat/audit-plan/${year}`);
  }

  /**
   * Fetch auditor capacity for a given year from ARat
   */
  async getCapacity(year: number): Promise<ApiResponse<CapacityResult>> {
    return await api.get<CapacityResult>(`/integrations/arat/capacity/${year}`);
  }
}

// Export singleton instance
export const integrationService = new IntegrationService();
