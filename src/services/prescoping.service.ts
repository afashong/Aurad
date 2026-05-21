/**
 * PreScoping Service
 * Handles pre-scoping analysis, risk prediction, and heatmap from PreRat + ARat
 */

import { api, ApiResponse } from './api';

export interface RiskPrediction {
  area: string;
  likelihood: 'high' | 'medium' | 'low';
  justification: string;
}

export interface DiscussionPoint {
  topic: string;
  question: string;
  evidence_needed: string;
}

export interface PreScopingAnalysis {
  success: boolean;
  riskPrediction: RiskPrediction[];
  discussionPoints: DiscussionPoint[];
  historicalInsights: {
    exceptions: Array<{ area: string; description: string; frequency: number }>;
    recurringRisks: string[];
    findingsByCategory: Record<string, Array<{ id: string; title: string; severity: string }>>;
  };
  recommendedScope: string;
  keyControls: string[];
  error?: string;
}

export interface RiskHeatmap {
  success: boolean;
  heatmap: {
    riskLevel: string;
    findingsCount: number;
    department: string;
    auditType: string;
    preRatTopRisks?: Array<{ area: string; level: string }>;
    preRatRecommendations?: string[];
  };
  aratAssessment?: {
    riskLevel: string;
    score: number;
    factors: Array<{ factor: string; weight: number; score: number }>;
  };
  error?: string;
}

export interface HistoricalException {
  area: string;
  description: string;
  frequency: number;
}

export interface ChecklistSection {
  title: string;
  controls: Array<{
    id: string;
    description: string;
    reference: string;
    type: 'preventive' | 'detective' | 'corrective';
  }>;
}

export interface GeneratedChecklist {
  success: boolean;
  checklist?: {
    sections: ChecklistSection[];
  };
  generatedBy?: string;
  error?: string;
}

class PreScopingService {
  /**
   * AI-powered pre-scoping analysis
   */
  async analyze(
    auditType: string,
    department?: string,
    auditId?: string
  ): Promise<ApiResponse<PreScopingAnalysis>> {
    return await api.post<PreScopingAnalysis>('/integrations/prescoping/analyze', {
      audit_type: auditType,
      department,
      audit_id: auditId,
    });
  }

  /**
   * Get risk heatmap for kickoff meeting
   */
  async getHeatmap(auditId: string): Promise<ApiResponse<RiskHeatmap>> {
    return await api.get<RiskHeatmap>(`/integrations/prescoping/heatmap/${auditId}`);
  }

  /**
   * Pull historical exceptions from PreRat
   */
  async getHistoricalExceptions(
    auditType: string,
    department?: string
  ): Promise<ApiResponse<{ success: boolean; exceptions: HistoricalException[]; recurringRisks: string[] }>> {
    const params: Record<string, string> = { audit_type: auditType };
    if (department) params.department = department;
    return await api.get<{ success: boolean; exceptions: HistoricalException[]; recurringRisks: string[] }>(
      '/integrations/prerat/historical-exceptions',
      params
    );
  }

  /**
   * Pull historical findings from AURA
   */
  async getHistoricalFindings(
    auditType: string,
    department?: string
  ): Promise<ApiResponse<{ success: boolean; findingsByCategory: Record<string, any[]>; count: number }>> {
    const params: Record<string, string> = { audit_type: auditType };
    if (department) params.department = department;
    return await api.get<{ success: boolean; findingsByCategory: Record<string, any[]>; count: number }>(
      '/integrations/prerat/historical-findings',
      params
    );
  }

  /**
   * Generate dynamic checklist using AI
   */
  async generateChecklist(
    auditType: string,
    auditId?: string
  ): Promise<ApiResponse<GeneratedChecklist>> {
    return await api.post<GeneratedChecklist>('/integrations/prerat/checklist/generate', {
      audit_type: auditType,
      audit_id: auditId,
    });
  }

  /**
   * Push finalized checklist to PreRat
   */
  async pushChecklist(
    auditId: string,
    checklist: Record<string, unknown>
  ): Promise<ApiResponse<{ success: boolean; message: string; preratChecklistId?: string }>> {
    return await api.post<{ success: boolean; message: string; preratChecklistId?: string }>(
      `/integrations/prerat/checklist/${auditId}`,
      { checklist }
    );
  }

  /**
   * Get risk profile from ARat
   */
  async getRiskProfile(
    department?: string,
    auditId?: string
  ): Promise<ApiResponse<{ success: boolean; riskProfile?: any; riskHeatmap?: any }>> {
    const params: Record<string, string> = {};
    if (department) params.department = department;
    if (auditId) params.audit_id = auditId;
    return await api.get<{ success: boolean; riskProfile?: any; riskHeatmap?: any }>(
      '/integrations/arat/risk-profile',
      params
    );
  }

  /**
   * Push insights to ARat for continuous learning
   */
  async pushInsightsToARat(
    auditId: string,
    findings: Array<{ title: string; severity: string }>,
    riskPatterns: string[],
    recommendations: string[]
  ): Promise<ApiResponse<{ success: boolean; message: string }>> {
    return await api.post<{ success: boolean; message: string }>('/integrations/arat/insights', {
      audit_id: auditId,
      findings,
      risk_patterns: riskPatterns,
      recommendations,
    });
  }

  /**
   * Get audit plan from ARat
   */
  async getAuditPlan(year: number): Promise<ApiResponse<{ success: boolean; plan?: any; cached?: boolean }>> {
    return await api.get<{ success: boolean; plan?: any; cached?: boolean }>(`/integrations/arat/audit-plan/${year}`);
  }

  /**
   * Get auditor capacity from ARat
   */
  async getCapacity(year: number): Promise<ApiResponse<{ success: boolean; capacity: any[]; cached: boolean }>> {
    return await api.get<{ success: boolean; capacity: any[]; cached: boolean }>(`/integrations/arat/capacity/${year}`);
  }
}

// Export singleton instance
export const prescopingService = new PreScopingService();