import { api, API_BASE_URL } from './api';

export interface StudioAgent {
  id: string;
  name: string;
  version: string;
  type: 'core' | 'custom';
  status: 'active' | 'disabled' | 'testing';
  description: string;
  capabilities: string[];
  lastUsed: string | null;
  successRate: number | null;
  triggerEvents: string[];
}

export interface StudioSkill {
  id: string;
  name: string;
  skillType: 'framework' | 'procedure' | 'template';
  fileSize: number;
  lastModified: string;
  filename: string;
}

export interface AgentExecutionLog {
  id: string;
  agentId: string;
  triggerType: string | null;
  triggerValue: string | null;
  inputData: Record<string, unknown> | null;
  outputData: Record<string, unknown> | null;
  success: boolean;
  errorMessage: string | null;
  executionTimeMs: number;
  createdAt: string;
}

export interface AgentTrigger {
  event: string;
  condition?: string;
  description?: string;
}

export interface AgentTool {
  name: string;
  description?: string;
  enabled: boolean;
}

export interface AgentLoadedSkill {
  id: string;
  name: string;
  filename: string;
  skillType: 'framework' | 'procedure' | 'template';
}

export interface AgentModelConfig {
  temperature: number;
  maxTokens: number;
  topP: number;
  model?: string;
}

export interface AgentStats {
  totalExecutions: number;
  successRate: number;
  avgExecutionTimeMs: number;
  lastUsed: string | null;
}

export interface AgentConfig {
  agentId: string;
  name: string;
  version: string;
  author?: string;
  type: 'core' | 'custom';
  status: 'active' | 'disabled' | 'testing';
  description: string;

  triggers: AgentTrigger[];
  triggerEvents: string[];

  systemPrompt?: string;

  tools: AgentTool[];
  capabilities: string[];
  loadedSkills: AgentLoadedSkill[];

  stats: AgentStats;
  modelConfig: AgentModelConfig;

  confidenceThreshold: number;
  maxRetries: number;
  timeoutMs: number;
  extraConfig: Record<string, unknown>;
}

export const studioService = {
  async getAgents(): Promise<StudioAgent[]> {
    const res = await api.get<{ agents: StudioAgent[] }>('/agents');
    return res.data?.agents ?? [];
  },

  async getSkills(): Promise<StudioSkill[]> {
    const res = await api.get<{ skills: StudioSkill[] }>('/skills');
    return res.data?.skills ?? [];
  },

  async toggleAgent(agentId: string, enabled: boolean): Promise<void> {
    await api.post(`/agents/${agentId}/toggle`, { status: enabled ? 'active' : 'disabled' });
  },

  async getAgentLogs(agentId: string): Promise<AgentExecutionLog[]> {
    const res = await api.get<{ logs: AgentExecutionLog[] }>(`/agents/${agentId}/logs`);
    return res.data?.logs ?? [];
  },

  async getAgentConfig(agentId: string): Promise<AgentConfig | null> {
    const res = await api.get<{ config: AgentConfig }>(`/agents/${agentId}/config`);
    return res.data?.config ?? null;
  },

  async saveAgentConfig(
    agentId: string,
    updates: Pick<AgentConfig, 'systemPrompt' | 'modelConfig' | 'confidenceThreshold' | 'maxRetries' | 'timeoutMs'>,
  ): Promise<{ success: boolean; error?: string }> {
    const res = await api.patch(`/agents/${agentId}/config`, updates);
    if (res.error) return { success: false, error: res.error };
    return { success: true };
  },

  async deleteAgent(agentId: string): Promise<{ success: boolean; error?: string }> {
    const res = await api.delete(`/agents/${agentId}`);
    if (res.error) return { success: false, error: res.error };
    return { success: true };
  },

  async uploadAgent(file: File): Promise<{
    success: boolean;
    agentId?: string;
    agentName?: string;
    error?: string;
    details?: string[];
  }> {
    const res = await api.uploadFile<{
      success: boolean;
      agent_id?: string;
      agent_name?: string;
      error?: string;
      details?: string[];
    }>('/agents/upload', file);
    if (res.error) return { success: false, error: res.error };
    if (!res.data?.success) {
      return { success: false, error: res.data?.error, details: res.data?.details };
    }
    return { success: true, agentId: res.data.agent_id, agentName: res.data.agent_name };
  },

  async uploadSkill(
    file: File,
    meta: { skillType: string; category: string },
  ): Promise<{ success: boolean; skillId?: string; skillName?: string; error?: string }> {
    // Backend expects 'subdir' as plural ('frameworks' | 'procedures' | 'templates')
    const subdirMap: Record<string, string> = {
      framework: 'frameworks',
      procedure: 'procedures',
      template:  'templates',
    };
    const subdir = subdirMap[meta.skillType] ?? meta.skillType;

    const res = await api.uploadFile<{
      skill: { path: string; name: string; filename: string; type: string };
      overwritten: boolean;
    }>('/skills/upload', file, { subdir });

    if (res.error) return { success: false, error: res.error };
    if (!res.data?.skill) return { success: false, error: 'Unexpected response from server' };

    return {
      success:   true,
      skillId:   res.data.skill.path,   // e.g. "frameworks/iso27001_controls.json"
      skillName: res.data.skill.name,   // stem without extension
    };
  },

  async deleteSkill(skillId: string): Promise<void> {
    await api.delete(`/skills/${skillId}`);
  },

  downloadSkillUrl(skillId: string): string {
    return `${API_BASE_URL}/skills/${skillId}/download`;
  },
};
