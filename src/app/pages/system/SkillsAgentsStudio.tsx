import { useState, useEffect } from 'react';
import {
  Settings, FileText, BookOpen, LayoutTemplate,
  Download, Trash2, Eye, ToggleLeft, ToggleRight,
  RefreshCw, Clock, TrendingUp, Zap, Hammer,
} from 'lucide-react';
import { Badge } from '../../components/ui/badge';
import { Button } from '../../components/ui/button';
import { Card } from '../../components/ui/card';
import { AgentBuilder } from '../../components/AgentBuilder';
import { AgentConfigModal } from '../../components/AgentConfigModal';
import { AgentLogsViewer } from '../../components/AgentLogsViewer';
import { AgentUploader } from '../../components/AgentUploader';
import { SkillUploader } from '../../components/SkillUploader';
import { useAuth } from '../../../contexts/AuthContext';
import { UserRole } from '../../../types/auth';
import {
  studioService,
  type StudioAgent,
  type StudioSkill,
  type AgentConfig,
} from '../../../services/studio.service';

// ─── helpers ────────────────────────────────────────────────────────────────

function fmtBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

function fmtDate(iso: string | null): string {
  if (!iso) return '—';
  return new Date(iso).toLocaleDateString('en-GB', {
    day: '2-digit', month: 'short', year: 'numeric',
  });
}

function fmtRelative(iso: string | null): string {
  if (!iso) return 'Never';
  const diff = Date.now() - new Date(iso).getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.floor(hrs / 24)}d ago`;
}

const STATUS_CONFIG = {
  active:   { label: 'Active',   color: 'bg-[#00A651]/10 text-[#00A651] border-[#00A651]/20', dot: 'bg-[#00A651]' },
  disabled: { label: 'Disabled', color: 'bg-[#E31E24]/10 text-[#E31E24] border-[#E31E24]/20', dot: 'bg-[#E31E24]' },
  testing:  { label: 'Testing',  color: 'bg-[#D4AF37]/10 text-[#D4AF37] border-[#D4AF37]/20', dot: 'bg-[#D4AF37]' },
} as const;

const SKILL_TYPE_CONFIG = {
  framework: { label: 'Frameworks', icon: BookOpen,       color: 'text-[#003087]' },
  procedure: { label: 'Procedures', icon: FileText,       color: 'text-[#00A651]' },
  template:  { label: 'Templates',  icon: LayoutTemplate, color: 'text-[#D4AF37]' },
} as const;

// ─── sub-components ─────────────────────────────────────────────────────────

function StatusBadge({ status }: { status: StudioAgent['status'] }) {
  const cfg = STATUS_CONFIG[status];
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium border ${cfg.color}`}>
      <span className={`w-1.5 h-1.5 rounded-full ${cfg.dot}`} />
      {cfg.label}
    </span>
  );
}

// ─── Main Page ───────────────────────────────────────────────────────────────

const TABS = [
  { id: 'agents', label: 'Active Agents' },
  { id: 'skills', label: 'Available Skills' },
  { id: 'build',  label: 'Build Agent' },
  { id: 'upload', label: 'Upload New' },
] as const;

type TabId = (typeof TABS)[number]['id'];

export const SkillsAgentsStudio = () => {
  const { user } = useAuth();
  const isSuperAdmin = user?.role === UserRole.SUPER_ADMIN;

  const [activeTab, setActiveTab] = useState<TabId>('agents');

  // Data
  const [agents, setAgents] = useState<StudioAgent[]>([]);
  const [skills, setSkills] = useState<StudioSkill[]>([]);
  const [loadingAgents, setLoadingAgents] = useState(true);
  const [loadingSkills, setLoadingSkills] = useState(true);

  // Modals
  const [configAgent, setConfigAgent] = useState<AgentConfig | null>(null);
  const [loadingConfigId, setLoadingConfigId] = useState<string | null>(null);
  const [logsAgentId, setLogsAgentId] = useState<string | null>(null);

  // Toggle state
  const [togglingId, setTogglingId] = useState<string | null>(null);

  // Delete state
  const [deletingId, setDeletingId] = useState<string | null>(null);

  // Upload refresh callbacks
  const [agentListKey, setAgentListKey] = useState(0);
  const [skillListKey, setSkillListKey] = useState(0);

  useEffect(() => {
    studioService.getAgents()
      .then(setAgents)
      .finally(() => setLoadingAgents(false));
  }, []);

  useEffect(() => {
    if (activeTab === 'skills' && skills.length === 0) {
      studioService.getSkills()
        .then(setSkills)
        .finally(() => setLoadingSkills(false));
    }
  }, [activeTab, skills.length]);

  const handleToggle = async (agent: StudioAgent) => {
    setTogglingId(agent.id);
    const nextEnabled = agent.status !== 'active';
    await studioService.toggleAgent(agent.id, nextEnabled);
    setAgents((prev) =>
      prev.map((a) =>
        a.id === agent.id ? { ...a, status: nextEnabled ? 'active' : 'disabled' } : a
      )
    );
    setTogglingId(null);
  };

  const handleOpenConfig = async (agent: StudioAgent) => {
    setLoadingConfigId(agent.id);
    const config = await studioService.getAgentConfig(agent.id);
    setLoadingConfigId(null);
    if (config) setConfigAgent(config);
  };

  const handleAgentUpdated = (updated: AgentConfig) => {
    setConfigAgent(updated);
    setAgents((prev) =>
      prev.map((a) =>
        a.id === updated.agentId ? { ...a, status: updated.status } : a
      )
    );
  };

  const handleDeleteSkill = async (skill: StudioSkill) => {
    setDeletingId(skill.id);
    await studioService.deleteSkill(skill.id);
    setSkills((prev) => prev.filter((s) => s.id !== skill.id));
    setDeletingId(null);
  };

  // Group skills by type
  const skillsByType = skills.reduce<Record<string, StudioSkill[]>>((acc, s) => {
    acc[s.skillType] = [...(acc[s.skillType] ?? []), s];
    return acc;
  }, {});

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-50 to-gray-100 p-6">
      {/* ── Header ── */}
      <div className="mb-8">
        <div className="flex items-center gap-3 mb-2">
          <div className="w-12 h-12 rounded-xl bg-[#003087]/10 flex items-center justify-center">
            <Zap className="w-6 h-6 text-[#003087]" />
          </div>
          <div>
            <h1 className="text-3xl font-bold text-[#003087]">Skills &amp; Agents Studio</h1>
            <p className="text-sm text-muted-foreground">
              Manage AI agents and knowledge skills — Super Admin only
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2 mt-4">
          <Badge className="bg-[#E31E24] text-white">Super Admin Only</Badge>
          <Badge variant="outline" className="border-[#003087]/30 text-[#003087]">
            {agents.length} agents · {skills.length} skills
          </Badge>
        </div>
      </div>

      {/* ── Tabs ── */}
      <div className="flex gap-1 mb-6 border-b border-gray-200">
        {TABS.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`px-5 py-3 border-b-2 text-sm font-medium transition-all ${
              activeTab === tab.id
                ? 'border-[#003087] text-[#003087]'
                : 'border-transparent text-muted-foreground hover:text-[#003087]'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* ── Tab 1: Active Agents ── */}
      {activeTab === 'agents' && (
        <div>
          {loadingAgents ? (
            <div className="flex items-center justify-center py-20">
              <RefreshCw className="w-8 h-8 text-[#003087] animate-spin" />
            </div>
          ) : agents.length === 0 ? (
            <div className="text-center py-20 text-muted-foreground">
              No agents registered yet.
            </div>
          ) : (
            <div className="grid grid-cols-1 lg:grid-cols-2 xl:grid-cols-3 gap-4">
              {agents.map((agent) => {
                const isCore = agent.type === 'core';
                return (
                  <Card
                    key={agent.id}
                    className="p-5 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)] flex flex-col gap-4"
                  >
                    {/* Card header */}
                    <div className="flex items-start justify-between gap-3">
                      <div className="flex items-center gap-3">
                        <div className={`w-10 h-10 rounded-xl flex items-center justify-center text-lg ${
                          isCore ? 'bg-[#003087]/10' : 'bg-[#D4AF37]/10'
                        }`}>
                          {isCore ? '🤖' : '🔧'}
                        </div>
                        <div>
                          <p className="font-semibold text-foreground leading-tight">{agent.name}</p>
                          <p className="text-xs text-muted-foreground font-mono">v{agent.version}</p>
                        </div>
                      </div>
                      <StatusBadge status={agent.status} />
                    </div>

                    {/* Description */}
                    <p className="text-sm text-muted-foreground line-clamp-2 leading-relaxed">
                      {agent.description}
                    </p>

                    {/* Capabilities */}
                    {agent.capabilities.length > 0 && (
                      <div className="flex flex-wrap gap-1.5">
                        {agent.capabilities.map((cap) => (
                          <span
                            key={cap}
                            className="px-2 py-0.5 bg-[#003087]/8 text-[#003087] text-xs rounded-md"
                          >
                            {cap}
                          </span>
                        ))}
                      </div>
                    )}

                    {/* Stats */}
                    <div className="flex items-center gap-4 text-xs text-muted-foreground border-t border-gray-100 pt-3">
                      <div className="flex items-center gap-1">
                        <Clock className="w-3 h-3" />
                        <span>{fmtRelative(agent.lastUsed)}</span>
                      </div>
                      {agent.successRate != null && (
                        <div className="flex items-center gap-1">
                          <TrendingUp className="w-3 h-3 text-[#00A651]" />
                          <span>{(agent.successRate * 100).toFixed(0)}% success</span>
                        </div>
                      )}
                    </div>

                    {/* Actions */}
                    <div className="flex items-center gap-2">
                      <Button
                        variant="outline"
                        size="sm"
                        className="flex-1 border-[#003087]/20 text-[#003087] hover:bg-[#003087]/5 text-xs"
                        disabled={loadingConfigId === agent.id}
                        onClick={() => handleOpenConfig(agent)}
                      >
                        {loadingConfigId === agent.id
                          ? <><RefreshCw className="w-3 h-3 mr-1 animate-spin" />Loading…</>
                          : <><Settings className="w-3 h-3 mr-1" />Configure</>
                        }
                      </Button>
                      <Button
                        variant="outline"
                        size="sm"
                        className="flex-1 border-gray-200 text-muted-foreground hover:text-foreground text-xs"
                        onClick={() => setLogsAgentId(agent.id)}
                      >
                        <Eye className="w-3 h-3 mr-1" />
                        View Logs
                      </Button>
                      {isSuperAdmin && (
                        <Button
                          variant="ghost"
                          size="sm"
                          disabled={togglingId === agent.id}
                          onClick={() => handleToggle(agent)}
                          className={`p-2 ${
                            agent.status === 'active'
                              ? 'text-[#00A651] hover:bg-[#00A651]/10'
                              : 'text-[#E31E24] hover:bg-[#E31E24]/10'
                          }`}
                          title={agent.status === 'active' ? 'Disable agent' : 'Enable agent'}
                        >
                          {togglingId === agent.id ? (
                            <RefreshCw className="w-4 h-4 animate-spin" />
                          ) : agent.status === 'active' ? (
                            <ToggleRight className="w-5 h-5" />
                          ) : (
                            <ToggleLeft className="w-5 h-5" />
                          )}
                        </Button>
                      )}
                    </div>
                  </Card>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* ── Tab 2: Available Skills ── */}
      {activeTab === 'skills' && (
        <div className="space-y-8">
          {loadingSkills ? (
            <div className="flex items-center justify-center py-20">
              <RefreshCw className="w-8 h-8 text-[#003087] animate-spin" />
            </div>
          ) : skills.length === 0 ? (
            <div className="text-center py-20 text-muted-foreground">
              No skills uploaded yet.
            </div>
          ) : (
            (Object.keys(SKILL_TYPE_CONFIG) as (keyof typeof SKILL_TYPE_CONFIG)[]).map((type) => {
              const group = skillsByType[type];
              if (!group || group.length === 0) return null;
              const cfg = SKILL_TYPE_CONFIG[type];
              const GroupIcon = cfg.icon;
              return (
                <div key={type}>
                  <div className="flex items-center gap-2 mb-3">
                    <GroupIcon className={`w-4 h-4 ${cfg.color}`} />
                    <h2 className={`font-semibold text-sm uppercase tracking-wide ${cfg.color}`}>
                      {cfg.label}
                    </h2>
                    <span className="text-xs text-muted-foreground">({group.length})</span>
                  </div>
                  <Card className="bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)] overflow-hidden">
                    <div className="divide-y divide-gray-100">
                      {group.map((skill) => (
                        <div
                          key={skill.id}
                          className="flex items-center gap-4 px-5 py-4 hover:bg-white/60 transition-colors"
                        >
                          <GroupIcon className={`w-4 h-4 flex-shrink-0 ${cfg.color}`} />
                          <div className="flex-1 min-w-0">
                            <p className="font-medium text-sm text-foreground truncate">{skill.name}</p>
                            <p className="text-xs text-muted-foreground font-mono">{skill.filename}</p>
                          </div>
                          <div className="hidden sm:flex items-center gap-6 text-xs text-muted-foreground">
                            <span>{fmtBytes(skill.fileSize)}</span>
                            <span>{fmtDate(skill.lastModified)}</span>
                          </div>
                          <div className="flex items-center gap-1">
                            <a
                              href={studioService.downloadSkillUrl(skill.id)}
                              download={skill.filename}
                              className="p-1.5 rounded-lg text-muted-foreground hover:text-[#003087] hover:bg-[#003087]/8 transition-colors"
                              title="Download"
                            >
                              <Download className="w-4 h-4" />
                            </a>
                            {isSuperAdmin && (
                              <button
                                disabled={deletingId === skill.id}
                                onClick={() => handleDeleteSkill(skill)}
                                className="p-1.5 rounded-lg text-muted-foreground hover:text-[#E31E24] hover:bg-[#E31E24]/8 transition-colors disabled:opacity-50"
                                title="Delete skill"
                              >
                                {deletingId === skill.id ? (
                                  <RefreshCw className="w-4 h-4 animate-spin" />
                                ) : (
                                  <Trash2 className="w-4 h-4" />
                                )}
                              </button>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                  </Card>
                </div>
              );
            })
          )}
        </div>
      )}

      {/* ── Tab 3: Build Agent ── */}
      {activeTab === 'build' && (
        <div>
          <div className="flex items-center gap-2 mb-6">
            <Hammer className="w-4 h-4 text-[#003087]" />
            <p className="text-sm text-muted-foreground">
              Configure a new agent visually — the YAML definition is generated automatically.
            </p>
          </div>
          <AgentBuilder
            onUploadSuccess={() => {
              setAgentListKey((k) => k + 1);
              studioService.getAgents().then(setAgents);
              setActiveTab('agents');
            }}
          />
        </div>
      )}

      {/* ── Tab 4: Upload New ── */}
      {activeTab === 'upload' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Agent uploader */}
          <Card className="p-6 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
            <div className="flex items-center gap-2 mb-4">
              <span className="text-lg">🤖</span>
              <h3 className="font-semibold text-[#003087]">Upload Agent</h3>
              <span className="text-xs text-muted-foreground">— YAML definition</span>
            </div>
            <AgentUploader
              key={agentListKey}
              onUploadSuccess={() => {
                setAgentListKey((k) => k + 1);
                studioService.getAgents().then(setAgents);
              }}
            />
          </Card>

          {/* Skill uploader */}
          <Card className="p-6 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
            <div className="flex items-center gap-2 mb-4">
              <span className="text-lg">📚</span>
              <h3 className="font-semibold text-[#003087]">Upload Skill</h3>
              <span className="text-xs text-muted-foreground">— JSON or Markdown</span>
            </div>
            <SkillUploader
              key={skillListKey}
              onUploadSuccess={() => {
                setSkillListKey((k) => k + 1);
                studioService.getSkills().then(setSkills);
              }}
            />
          </Card>
        </div>
      )}

      {/* ── Modals ── */}
      {configAgent && (
        <AgentConfigModal
          agent={configAgent}
          onClose={() => setConfigAgent(null)}
          onUpdate={handleAgentUpdated}
        />
      )}
      {logsAgentId && (
        <AgentLogsViewer agentId={logsAgentId} onClose={() => setLogsAgentId(null)} />
      )}
    </div>
  );
};
