import { useState, useCallback } from 'react';
import {
  Info, Zap, FileCode, Wrench, BookOpen, BarChart2,
  Sliders, ShieldAlert, CheckCircle, XCircle, Clock,
  TrendingUp, Timer, Hash, Save, Trash2, ToggleLeft,
  ToggleRight, RefreshCw, AlertTriangle, ExternalLink,
} from 'lucide-react';
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription,
} from './ui/dialog';
import { Badge } from './ui/badge';
import { Button } from './ui/button';
import { useAuth } from '../../contexts/AuthContext';
import { UserRole } from '../../types/auth';
import {
  studioService,
  type AgentConfig,
  type AgentTool,
  type AgentLoadedSkill,
} from '../../services/studio.service';

// ─── types ───────────────────────────────────────────────────────────────────

type TabId = 'overview' | 'config' | 'capabilities' | 'performance';

interface EditableFields {
  systemPrompt: string;
  temperature: number;
  maxTokens: number;
  topP: number;
  confidenceThreshold: number;
  maxRetries: number;
  timeoutMs: number;
}

// ─── constants ────────────────────────────────────────────────────────────────

const TABS: { id: TabId; label: string; icon: React.ElementType }[] = [
  { id: 'overview',     label: 'Overview',      icon: Info },
  { id: 'config',       label: 'Configuration', icon: Sliders },
  { id: 'capabilities', label: 'Capabilities',  icon: Wrench },
  { id: 'performance',  label: 'Performance',   icon: BarChart2 },
];

const STATUS_CFG = {
  active:   { label: 'Active',   cls: 'bg-[#00A651]/10 text-[#00A651] border-[#00A651]/30' },
  disabled: { label: 'Disabled', cls: 'bg-[#E31E24]/10 text-[#E31E24] border-[#E31E24]/30' },
  testing:  { label: 'Testing',  cls: 'bg-[#D4AF37]/10 text-[#D4AF37] border-[#D4AF37]/30' },
} as const;

const SKILL_TYPE_LABEL = {
  framework: 'Framework',
  procedure: 'Procedure',
  template:  'Template',
} as const;

// ─── small helpers ────────────────────────────────────────────────────────────

function SectionHeading({ icon: Icon, title }: { icon: React.ElementType; title: string }) {
  return (
    <div className="flex items-center gap-2 mb-4">
      <Icon className="w-4 h-4 text-[#003087]" />
      <h3 className="text-sm font-semibold text-[#003087] uppercase tracking-wide">{title}</h3>
    </div>
  );
}

function ReadonlyField({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div>
      <p className="text-xs font-medium text-muted-foreground mb-1">{label}</p>
      <div className="px-3 py-2 bg-gray-50 border border-gray-100 rounded-lg text-sm text-foreground">
        {value ?? <span className="text-muted-foreground italic">—</span>}
      </div>
    </div>
  );
}

function SliderField({
  label, value, min, max, step, onChange, readOnly, format,
}: {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  onChange: (v: number) => void;
  readOnly?: boolean;
  format?: (v: number) => string;
}) {
  const display = format ? format(value) : String(value);
  return (
    <div>
      <div className="flex items-center justify-between mb-1">
        <p className="text-xs font-medium text-muted-foreground">{label}</p>
        <span className="text-xs font-mono font-semibold text-[#003087]">{display}</span>
      </div>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        disabled={readOnly}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full accent-[#003087] disabled:opacity-50 disabled:cursor-not-allowed"
      />
      <div className="flex justify-between text-[10px] text-muted-foreground mt-0.5">
        <span>{min}</span>
        <span>{max}</span>
      </div>
    </div>
  );
}

function StatCard({ icon: Icon, label, value, sub }: {
  icon: React.ElementType; label: string; value: string; sub?: string;
}) {
  return (
    <div className="flex items-start gap-3 p-4 bg-gray-50 rounded-xl border border-gray-100">
      <div className="w-8 h-8 rounded-lg bg-[#003087]/8 flex items-center justify-center flex-shrink-0">
        <Icon className="w-4 h-4 text-[#003087]" />
      </div>
      <div>
        <p className="text-xs text-muted-foreground">{label}</p>
        <p className="text-lg font-bold text-foreground leading-tight">{value}</p>
        {sub && <p className="text-[11px] text-muted-foreground">{sub}</p>}
      </div>
    </div>
  );
}

// ─── main component ───────────────────────────────────────────────────────────

interface AgentConfigModalProps {
  agent: AgentConfig;
  onClose: () => void;
  onUpdate: (agent: AgentConfig) => void;
}

export function AgentConfigModal({ agent, onClose, onUpdate }: AgentConfigModalProps) {
  const { user } = useAuth();
  const isSuperAdmin = user?.role === UserRole.SUPER_ADMIN;
  const isCustom = agent.type === 'custom';
  const canEdit = isSuperAdmin && isCustom;

  const [activeTab, setActiveTab] = useState<TabId>('overview');

  // Editable state — initialised from agent
  const [fields, setFields] = useState<EditableFields>({
    systemPrompt:        agent.systemPrompt ?? '',
    temperature:         agent.modelConfig.temperature,
    maxTokens:           agent.modelConfig.maxTokens,
    topP:                agent.modelConfig.topP,
    confidenceThreshold: agent.confidenceThreshold,
    maxRetries:          agent.maxRetries,
    timeoutMs:           agent.timeoutMs,
  });
  const [dirty, setDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saveOk, setSaveOk] = useState(false);

  // Toggle state
  const [toggling, setToggling] = useState(false);
  const [currentStatus, setCurrentStatus] = useState(agent.status);

  // Delete state
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const setField = useCallback(<K extends keyof EditableFields>(key: K, val: EditableFields[K]) => {
    setFields((prev) => ({ ...prev, [key]: val }));
    setDirty(true);
    setSaveOk(false);
    setSaveError(null);
  }, []);

  const handleSave = async () => {
    setSaving(true);
    setSaveError(null);
    const res = await studioService.saveAgentConfig(agent.agentId, {
      systemPrompt:        fields.systemPrompt,
      confidenceThreshold: fields.confidenceThreshold,
      maxRetries:          fields.maxRetries,
      timeoutMs:           fields.timeoutMs,
      modelConfig: {
        temperature: fields.temperature,
        maxTokens:   fields.maxTokens,
        topP:        fields.topP,
        model:       agent.modelConfig.model,
      },
    });
    setSaving(false);
    if (!res.success) {
      setSaveError(res.error ?? 'Save failed');
      return;
    }
    setSaveOk(true);
    setDirty(false);
    onUpdate({
      ...agent,
      systemPrompt:        fields.systemPrompt,
      confidenceThreshold: fields.confidenceThreshold,
      maxRetries:          fields.maxRetries,
      timeoutMs:           fields.timeoutMs,
      status:              currentStatus,
      modelConfig: {
        ...agent.modelConfig,
        temperature: fields.temperature,
        maxTokens:   fields.maxTokens,
        topP:        fields.topP,
      },
    });
  };

  const handleToggle = async () => {
    setToggling(true);
    const next = currentStatus === 'active' ? 'disabled' : 'active';
    await studioService.toggleAgent(agent.agentId, next === 'active');
    setCurrentStatus(next);
    setToggling(false);
    onUpdate({ ...agent, status: next });
  };

  const handleDelete = async () => {
    setDeleting(true);
    const res = await studioService.deleteAgent(agent.agentId);
    setDeleting(false);
    if (!res.success) {
      setDeleteError(res.error ?? 'Delete failed');
      return;
    }
    onClose();
  };

  const fmtRelative = (iso: string | null) => {
    if (!iso) return 'Never';
    const diff = Date.now() - new Date(iso).getTime();
    const m = Math.floor(diff / 60000);
    if (m < 60) return `${m}m ago`;
    const h = Math.floor(m / 60);
    if (h < 24) return `${h}h ago`;
    return `${Math.floor(h / 24)}d ago`;
  };

  return (
    <Dialog open onOpenChange={(open) => { if (!open) onClose(); }}>
      <DialogContent className="max-w-3xl p-0 gap-0 overflow-hidden max-h-[90vh] flex flex-col">

        {/* ── Header ── */}
        <DialogHeader className="px-6 py-5 border-b border-gray-100 flex-shrink-0">
          <div className="flex items-start gap-4 pr-6">
            <div className={`w-11 h-11 rounded-xl flex items-center justify-center text-xl flex-shrink-0 ${
              isCustom ? 'bg-[#D4AF37]/10' : 'bg-[#003087]/10'
            }`}>
              {isCustom ? '🔧' : '🤖'}
            </div>
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <DialogTitle className="text-[#003087] text-lg">{agent.name}</DialogTitle>
                <span className="text-xs font-mono text-muted-foreground">v{agent.version}</span>
                <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium border ${STATUS_CFG[currentStatus].cls}`}>
                  <span className={`w-1.5 h-1.5 rounded-full ${currentStatus === 'active' ? 'bg-[#00A651]' : currentStatus === 'disabled' ? 'bg-[#E31E24]' : 'bg-[#D4AF37]'}`} />
                  {STATUS_CFG[currentStatus].label}
                </span>
                <Badge variant="outline" className={`text-xs ${isCustom ? 'border-[#D4AF37]/40 text-[#D4AF37]' : 'border-[#003087]/30 text-[#003087]'}`}>
                  {isCustom ? 'Custom' : 'Core'}
                </Badge>
              </div>
              <DialogDescription className="text-sm mt-0.5 line-clamp-1">
                {agent.description}
              </DialogDescription>
            </div>
          </div>

          {/* Internal tabs */}
          <div className="flex gap-0.5 mt-4 -mb-5">
            {TABS.map((tab) => {
              const Icon = tab.icon;
              return (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`flex items-center gap-1.5 px-3 py-2 text-sm border-b-2 transition-all ${
                    activeTab === tab.id
                      ? 'border-[#003087] text-[#003087] font-medium'
                      : 'border-transparent text-muted-foreground hover:text-[#003087]'
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  {tab.label}
                </button>
              );
            })}
          </div>
        </DialogHeader>

        {/* ── Scrollable body ── */}
        <div className="flex-1 overflow-y-auto px-6 py-6 space-y-8">

          {/* ════ TAB: Overview ════ */}
          {activeTab === 'overview' && (
            <>
              {/* 1. Basic Info */}
              <section>
                <SectionHeading icon={Info} title="1 · Basic Info" />
                <div className="grid grid-cols-2 gap-3">
                  <ReadonlyField label="Agent ID"  value={<span className="font-mono text-xs">{agent.agentId}</span>} />
                  <ReadonlyField label="Version"   value={agent.version} />
                  <ReadonlyField label="Author"    value={agent.author} />
                  <ReadonlyField label="Type"      value={isCustom ? 'Custom YAML' : 'Core (built-in)'} />
                </div>
                <div className="mt-3">
                  <ReadonlyField label="Description" value={agent.description} />
                </div>
                {agent.modelConfig.model && (
                  <div className="mt-3">
                    <ReadonlyField label="Model" value={<span className="font-mono text-xs">{agent.modelConfig.model}</span>} />
                  </div>
                )}
              </section>

              <hr className="border-gray-100" />

              {/* 2. Triggers */}
              <section>
                <SectionHeading icon={Zap} title="2 · Triggers" />
                {agent.triggers.length === 0 && agent.triggerEvents.length === 0 ? (
                  <p className="text-sm text-muted-foreground italic">No triggers configured.</p>
                ) : agent.triggers.length > 0 ? (
                  <div className="space-y-2">
                    {agent.triggers.map((t, i) => (
                      <div key={i} className="flex items-start gap-3 p-3 bg-gray-50 rounded-lg border border-gray-100">
                        <div className="w-5 h-5 rounded-full bg-[#003087]/10 flex items-center justify-center flex-shrink-0 mt-0.5">
                          <Zap className="w-2.5 h-2.5 text-[#003087]" />
                        </div>
                        <div>
                          <p className="text-sm font-mono font-medium text-foreground">{t.event}</p>
                          {t.condition && (
                            <p className="text-xs font-mono text-muted-foreground mt-0.5">
                              if: <span className="text-[#003087]">{t.condition}</span>
                            </p>
                          )}
                          {t.description && (
                            <p className="text-xs text-muted-foreground mt-0.5">{t.description}</p>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="flex flex-wrap gap-2">
                    {agent.triggerEvents.map((ev) => (
                      <span key={ev} className="px-2.5 py-1 bg-[#003087]/8 text-[#003087] text-xs rounded-md font-mono">
                        {ev}
                      </span>
                    ))}
                  </div>
                )}
                {!isCustom && (
                  <p className="text-xs text-muted-foreground mt-3 flex items-center gap-1">
                    <Info className="w-3 h-3" />
                    Triggers for core agents are read-only.
                  </p>
                )}
              </section>
            </>
          )}

          {/* ════ TAB: Configuration ════ */}
          {activeTab === 'config' && (
            <>
              {/* 3. System Prompt */}
              <section>
                <SectionHeading icon={FileCode} title="3 · System Prompt" />
                {!isCustom ? (
                  <p className="text-sm text-muted-foreground italic">
                    System prompt for core agents is managed internally and cannot be edited.
                  </p>
                ) : (
                  <div>
                    <textarea
                      value={fields.systemPrompt}
                      onChange={(e) => setField('systemPrompt', e.target.value)}
                      readOnly={!canEdit}
                      rows={10}
                      spellCheck={false}
                      className={`
                        w-full px-4 py-3 font-mono text-xs rounded-xl border resize-y leading-relaxed
                        focus:outline-none focus:ring-2 focus:ring-[#003087]/20 focus:border-[#003087]/40
                        ${canEdit
                          ? 'bg-white border-gray-200 text-foreground'
                          : 'bg-gray-50 border-gray-100 text-muted-foreground cursor-not-allowed'
                        }
                      `}
                      placeholder={canEdit ? 'Enter system prompt…' : ''}
                    />
                    <div className="flex items-center justify-between mt-1.5">
                      <p className="text-[11px] text-muted-foreground">
                        {fields.systemPrompt.length.toLocaleString()} characters
                      </p>
                      {!canEdit && (
                        <p className="text-[11px] text-muted-foreground flex items-center gap-1">
                          <Info className="w-3 h-3" />
                          Super Admin required to edit
                        </p>
                      )}
                    </div>
                  </div>
                )}
              </section>

              <hr className="border-gray-100" />

              {/* 7. Model Configuration */}
              <section>
                <SectionHeading icon={Sliders} title="7 · Model Configuration" />
                <div className="space-y-5">
                  <SliderField
                    label="Temperature"
                    value={fields.temperature}
                    min={0} max={1} step={0.05}
                    onChange={(v) => setField('temperature', v)}
                    readOnly={!canEdit}
                    format={(v) => v.toFixed(2)}
                  />
                  <SliderField
                    label="Top-P"
                    value={fields.topP}
                    min={0} max={1} step={0.05}
                    onChange={(v) => setField('topP', v)}
                    readOnly={!canEdit}
                    format={(v) => v.toFixed(2)}
                  />
                  <div>
                    <p className="text-xs font-medium text-muted-foreground mb-1">Max Tokens</p>
                    <input
                      type="number"
                      value={fields.maxTokens}
                      readOnly={!canEdit}
                      onChange={(e) => setField('maxTokens', Number(e.target.value))}
                      className={`
                        w-full px-3 py-2 border rounded-lg text-sm font-mono
                        focus:outline-none focus:ring-2 focus:ring-[#003087]/20
                        ${canEdit ? 'bg-white border-gray-200' : 'bg-gray-50 border-gray-100 cursor-not-allowed'}
                      `}
                    />
                  </div>

                  <hr className="border-gray-100" />

                  <div>
                    <p className="text-xs font-medium text-muted-foreground mb-3">Execution Settings</p>
                    <div className="grid grid-cols-3 gap-3">
                      {[
                        { label: 'Confidence Threshold', key: 'confidenceThreshold' as const, pct: true },
                        { label: 'Max Retries',          key: 'maxRetries' as const,          pct: false },
                        { label: 'Timeout (ms)',         key: 'timeoutMs' as const,           pct: false },
                      ].map(({ label, key, pct }) => (
                        <div key={key}>
                          <p className="text-[11px] font-medium text-muted-foreground mb-1">{label}</p>
                          <input
                            type="number"
                            value={fields[key]}
                            readOnly={!canEdit}
                            step={pct ? 0.05 : 1}
                            min={pct ? 0 : 0}
                            max={pct ? 1 : undefined}
                            onChange={(e) => setField(key, Number(e.target.value))}
                            className={`
                              w-full px-3 py-2 border rounded-lg text-sm font-mono
                              focus:outline-none focus:ring-2 focus:ring-[#003087]/20
                              ${canEdit ? 'bg-white border-gray-200' : 'bg-gray-50 border-gray-100 cursor-not-allowed'}
                            `}
                          />
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </section>
            </>
          )}

          {/* ════ TAB: Capabilities ════ */}
          {activeTab === 'capabilities' && (
            <>
              {/* 4. Tools & Capabilities */}
              <section>
                <SectionHeading icon={Wrench} title="4 · Tools &amp; Capabilities" />

                {agent.capabilities.length > 0 && (
                  <div className="mb-4">
                    <p className="text-xs font-medium text-muted-foreground mb-2">Capabilities</p>
                    <div className="flex flex-wrap gap-1.5">
                      {agent.capabilities.map((cap) => (
                        <span key={cap} className="px-2.5 py-1 bg-[#003087]/8 text-[#003087] text-xs rounded-md">
                          {cap}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {agent.tools.length === 0 ? (
                  <p className="text-sm text-muted-foreground italic">No tools registered.</p>
                ) : (
                  <div className="space-y-2">
                    <p className="text-xs font-medium text-muted-foreground mb-2">Enabled Tools</p>
                    {agent.tools.map((tool: AgentTool) => (
                      <div key={tool.name} className="flex items-center gap-3 px-3 py-2.5 bg-gray-50 rounded-lg border border-gray-100">
                        <div className={`w-2 h-2 rounded-full flex-shrink-0 ${tool.enabled ? 'bg-[#00A651]' : 'bg-gray-300'}`} />
                        <div className="flex-1 min-w-0">
                          <p className="text-sm font-mono font-medium text-foreground">{tool.name}</p>
                          {tool.description && (
                            <p className="text-xs text-muted-foreground truncate">{tool.description}</p>
                          )}
                        </div>
                        <span className={`text-[11px] font-medium ${tool.enabled ? 'text-[#00A651]' : 'text-gray-400'}`}>
                          {tool.enabled ? 'ON' : 'OFF'}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              <hr className="border-gray-100" />

              {/* 5. Loaded Skills */}
              <section>
                <SectionHeading icon={BookOpen} title="5 · Loaded Skills" />
                {agent.loadedSkills.length === 0 ? (
                  <p className="text-sm text-muted-foreground italic">No skills loaded.</p>
                ) : (
                  <div className="space-y-2">
                    {agent.loadedSkills.map((skill: AgentLoadedSkill) => (
                      <div key={skill.id} className="flex items-center gap-3 px-3 py-2.5 bg-gray-50 rounded-lg border border-gray-100">
                        <BookOpen className="w-4 h-4 text-[#D4AF37] flex-shrink-0" />
                        <div className="flex-1 min-w-0">
                          <p className="text-sm font-medium text-foreground truncate">{skill.name}</p>
                          <p className="text-xs font-mono text-muted-foreground truncate">{skill.filename}</p>
                        </div>
                        <span className="text-[11px] px-1.5 py-0.5 bg-[#D4AF37]/10 text-[#D4AF37] rounded font-medium">
                          {SKILL_TYPE_LABEL[skill.skillType]}
                        </span>
                        <a
                          href={studioService.downloadSkillUrl(skill.id)}
                          download={skill.filename}
                          className="p-1 rounded text-muted-foreground hover:text-[#003087] transition-colors"
                          title="Download skill file"
                        >
                          <ExternalLink className="w-3.5 h-3.5" />
                        </a>
                      </div>
                    ))}
                  </div>
                )}
              </section>
            </>
          )}

          {/* ════ TAB: Performance ════ */}
          {activeTab === 'performance' && (
            <>
              {/* 6. Performance Stats */}
              <section>
                <SectionHeading icon={BarChart2} title="6 · Performance Stats" />
                <div className="grid grid-cols-2 gap-3">
                  <StatCard
                    icon={Hash}
                    label="Total Executions"
                    value={agent.stats.totalExecutions.toLocaleString()}
                  />
                  <StatCard
                    icon={TrendingUp}
                    label="Success Rate"
                    value={`${(agent.stats.successRate * 100).toFixed(1)}%`}
                    sub={`${Math.round(agent.stats.totalExecutions * agent.stats.successRate)} successful`}
                  />
                  <StatCard
                    icon={Timer}
                    label="Avg Execution Time"
                    value={agent.stats.avgExecutionTimeMs > 0
                      ? agent.stats.avgExecutionTimeMs >= 1000
                        ? `${(agent.stats.avgExecutionTimeMs / 1000).toFixed(1)}s`
                        : `${agent.stats.avgExecutionTimeMs}ms`
                      : '—'
                    }
                  />
                  <StatCard
                    icon={Clock}
                    label="Last Used"
                    value={fmtRelative(agent.stats.lastUsed)}
                    sub={agent.stats.lastUsed
                      ? new Date(agent.stats.lastUsed).toLocaleDateString('en-GB', {
                          day: '2-digit', month: 'short', year: 'numeric',
                        })
                      : undefined
                    }
                  />
                </div>
              </section>

              <hr className="border-gray-100" />

              {/* 8. Actions */}
              {isSuperAdmin && (
                <section>
                  <SectionHeading icon={ShieldAlert} title="8 · Actions" />
                  <div className="space-y-3">

                    {/* Toggle */}
                    <div className="flex items-center justify-between p-4 bg-gray-50 rounded-xl border border-gray-100">
                      <div>
                        <p className="text-sm font-medium text-foreground">
                          {currentStatus === 'active' ? 'Disable Agent' : 'Enable Agent'}
                        </p>
                        <p className="text-xs text-muted-foreground mt-0.5">
                          {currentStatus === 'active'
                            ? 'Agent will stop processing new triggers immediately.'
                            : 'Agent will resume processing triggers.'}
                        </p>
                      </div>
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={toggling}
                        onClick={handleToggle}
                        className={currentStatus === 'active'
                          ? 'border-[#E31E24]/30 text-[#E31E24] hover:bg-[#E31E24]/5'
                          : 'border-[#00A651]/30 text-[#00A651] hover:bg-[#00A651]/5'
                        }
                      >
                        {toggling ? (
                          <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                        ) : currentStatus === 'active' ? (
                          <><ToggleLeft className="w-3.5 h-3.5" /> Disable</>
                        ) : (
                          <><ToggleRight className="w-3.5 h-3.5" /> Enable</>
                        )}
                      </Button>
                    </div>

                    {/* Delete (custom agents only) */}
                    {isCustom && (
                      <div className="p-4 bg-[#E31E24]/5 rounded-xl border border-[#E31E24]/20">
                        {!confirmDelete ? (
                          <div className="flex items-center justify-between">
                            <div>
                              <p className="text-sm font-medium text-[#E31E24]">Delete Agent</p>
                              <p className="text-xs text-muted-foreground mt-0.5">
                                Permanently removes this agent and all its execution history.
                              </p>
                            </div>
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => setConfirmDelete(true)}
                              className="border-[#E31E24]/30 text-[#E31E24] hover:bg-[#E31E24]/8"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                              Delete
                            </Button>
                          </div>
                        ) : (
                          <div className="space-y-3">
                            <div className="flex items-center gap-2 text-[#E31E24]">
                              <AlertTriangle className="w-4 h-4 flex-shrink-0" />
                              <p className="text-sm font-medium">
                                Delete <span className="font-bold">{agent.name}</span>? This cannot be undone.
                              </p>
                            </div>
                            {deleteError && (
                              <p className="text-xs text-[#E31E24] bg-[#E31E24]/10 px-3 py-2 rounded-lg">
                                {deleteError}
                              </p>
                            )}
                            <div className="flex gap-2">
                              <Button
                                size="sm"
                                disabled={deleting}
                                onClick={handleDelete}
                                className="bg-[#E31E24] hover:bg-[#E31E24]/90 text-white"
                              >
                                {deleting
                                  ? <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                                  : <><Trash2 className="w-3.5 h-3.5" /> Confirm Delete</>
                                }
                              </Button>
                              <Button
                                variant="outline"
                                size="sm"
                                disabled={deleting}
                                onClick={() => { setConfirmDelete(false); setDeleteError(null); }}
                              >
                                Cancel
                              </Button>
                            </div>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </section>
              )}
            </>
          )}
        </div>

        {/* ── Sticky footer ── */}
        {canEdit && dirty && (
          <div className="flex-shrink-0 flex items-center justify-between gap-3 px-6 py-4 border-t border-gray-100 bg-white/80 backdrop-blur-sm">
            <div className="flex items-center gap-2 text-sm">
              {saveOk && (
                <span className="flex items-center gap-1.5 text-[#00A651]">
                  <CheckCircle className="w-4 h-4" /> Saved
                </span>
              )}
              {saveError && (
                <span className="flex items-center gap-1.5 text-[#E31E24]">
                  <XCircle className="w-4 h-4" /> {saveError}
                </span>
              )}
              {!saveOk && !saveError && (
                <span className="text-muted-foreground">You have unsaved changes.</span>
              )}
            </div>
            <Button
              size="sm"
              disabled={saving}
              onClick={handleSave}
              className="bg-[#003087] hover:bg-[#003087]/90 text-white"
            >
              {saving
                ? <><RefreshCw className="w-3.5 h-3.5 animate-spin" /> Saving…</>
                : <><Save className="w-3.5 h-3.5" /> Save Changes</>
              }
            </Button>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
