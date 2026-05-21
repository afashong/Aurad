import React, { useCallback, useEffect, useRef, useState } from 'react';
import yaml from 'js-yaml';
import { Light as SyntaxHighlighter } from 'react-syntax-highlighter';
import yamlLang from 'react-syntax-highlighter/dist/esm/languages/hljs/yaml';
import { githubGist } from 'react-syntax-highlighter/dist/esm/styles/hljs';
import {
  BookOpen,
  Check,
  ChevronDown,
  Copy,
  Download,
  FlaskConical,
  HelpCircle,
  Loader2,
  Plus,
  Rocket,
  Settings2,
  Sparkles,
  X,
  Zap,
} from 'lucide-react';
import { Badge } from './ui/badge';
import { Button } from './ui/button';
import { Checkbox } from './ui/checkbox';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from './ui/dialog';
import { Input } from './ui/input';
import { Popover, PopoverContent, PopoverTrigger } from './ui/popover';
import { Slider } from './ui/slider';
import { Textarea } from './ui/textarea';
import { studioService, type StudioSkill } from '../../services/studio.service';

SyntaxHighlighter.registerLanguage('yaml', yamlLang);

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const DOCUMENT_TYPES = [
  { value: 'evidence', label: 'Evidence' },
  { value: 'policy', label: 'Policy' },
  { value: 'procedure', label: 'Procedure' },
  { value: 'report', label: 'Report' },
  { value: 'correspondence', label: 'Correspondence' },
  { value: 'financial_statement', label: 'Financial Statement' },
  { value: 'audit_program', label: 'Audit Program' },
  { value: 'risk_register', label: 'Risk Register' },
  { value: 'other', label: 'Other' },
];

const AUDIT_TYPES = [
  { value: 'retail_banking', label: 'Retail Banking' },
  { value: 'corporate_banking', label: 'Corporate Banking' },
  { value: 'treasury', label: 'Treasury' },
  { value: 'operations', label: 'Operations' },
  { value: 'compliance', label: 'Compliance' },
  { value: 'it_audit', label: 'IT Audit' },
  { value: 'credit_risk', label: 'Credit Risk' },
  { value: 'market_risk', label: 'Market Risk' },
  { value: 'aml_kyc', label: 'AML / KYC' },
  { value: 'governance', label: 'Governance' },
];

const TONE_OPTIONS = [
  {
    id: 'professional' as const,
    label: 'Professional',
    hint: 'Formal, structured, suitable for audit reports',
  },
  {
    id: 'technical' as const,
    label: 'Technical',
    hint: 'Detailed, standards-referenced, precise',
  },
  {
    id: 'conversational' as const,
    label: 'Conversational',
    hint: 'Clear, accessible, easy to understand',
  },
];

const PROMPT_EXAMPLES = [
  'You are an internal audit specialist. When reviewing this document, identify any compliance gaps, control weaknesses, or risk indicators. Focus on deviations from policy, missing approvals, and anomalous patterns.',
  'Analyse this document for evidence supporting the current audit objective. Extract key findings, dates, responsible parties, and any exceptions or overrides noted.',
  'Review this document and assess whether the described controls are operating effectively. Identify any red flags that warrant further investigation.',
];

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

interface FormState {
  name: string;
  description: string;
  version: string;
  triggerDocumentUpload: boolean;
  documentTypes: string[];
  auditTypes: string[];
  keywords: string[];
  systemPrompt: string;
  tone: 'professional' | 'technical' | 'conversational';
  selectedSkills: string[];
  temperature: number;
  maxTokens: number;
}

type ValidationErrors = Partial<Record<keyof FormState | 'triggers', string>>;

interface Props {
  onUploadSuccess?: () => void;
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function toAgentId(name: string): string {
  return (
    name.trim().toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '') ||
    'my-agent'
  );
}

function buildYaml(form: FormState, skills: StudioSkill[]): string {
  const toneInstructions: Record<FormState['tone'], string> = {
    professional:
      'Always respond in a professional, formal tone suitable for internal audit documentation and executive stakeholders.',
    technical:
      'Provide technically detailed responses with specific references to standards, regulations, and control frameworks.',
    conversational:
      'Use clear, accessible language that is easy to understand for all stakeholders regardless of technical background.',
  };

  const selectedSkillFiles = skills
    .filter(s => form.selectedSkills.includes(s.id))
    .map(s => s.filename);

  const triggers = [];
  if (form.triggerDocumentUpload) {
    const t: Record<string, unknown> = { event: 'document_upload' };
    if (form.documentTypes.length) t.document_types = form.documentTypes;
    if (form.auditTypes.length) t.audit_types = form.auditTypes;
    if (form.keywords.length) t.keywords = form.keywords;
    triggers.push(t);
  }

  const config = {
    agent_id: toAgentId(form.name),
    name: form.name.trim(),
    version: form.version,
    description: form.description.trim() || null,
    status: 'active',
    triggers,
    prompt: {
      system: [form.systemPrompt.trim(), toneInstructions[form.tone]]
        .filter(Boolean)
        .join('\n\n'),
      tone: form.tone,
    },
    knowledge: selectedSkillFiles,
    performance: {
      model: 'qwen2.5:14b-instruct',
      temperature: Math.round(form.temperature * 100) / 100,
      max_tokens: form.maxTokens,
      timeout_seconds: 60,
      max_concurrent_requests: 3,
    },
    format: 'text',
  };

  return yaml.dump(config, { lineWidth: 80, noRefs: true, indent: 2 });
}

function validate(form: FormState): ValidationErrors {
  const errs: ValidationErrors = {};
  if (!form.name.trim()) errs.name = 'Agent name is required.';
  if (!form.systemPrompt.trim()) errs.systemPrompt = 'System prompt is required.';
  if (!form.triggerDocumentUpload) errs.triggers = 'At least one trigger must be selected.';
  return errs;
}

function downloadFile(content: string, filename: string, mimeType: string): void {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

// ---------------------------------------------------------------------------
// Sub-components
// ---------------------------------------------------------------------------

function SectionCard({
  number,
  icon,
  title,
  hint,
  children,
}: {
  number: number;
  icon: React.ReactNode;
  title: string;
  hint?: string;
  children: React.ReactNode;
}) {
  return (
    <div className="rounded-xl border border-gray-200 bg-white shadow-sm overflow-hidden">
      <div className="flex items-center gap-3 border-b border-gray-100 bg-gray-50 px-5 py-4">
        <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[#003087] text-xs font-bold text-white">
          {number}
        </span>
        <span className="text-[#003087]">{icon}</span>
        <div>
          <p className="text-sm font-semibold text-gray-800">{title}</p>
          {hint && <p className="text-xs text-gray-500">{hint}</p>}
        </div>
      </div>
      <div className="p-5 space-y-4">{children}</div>
    </div>
  );
}

function FieldLabel({
  label,
  tooltip,
  required,
}: {
  label: string;
  tooltip?: string;
  required?: boolean;
}) {
  return (
    <div className="flex items-center gap-1.5 mb-1.5">
      <label className="text-sm font-medium text-gray-700">
        {label}
        {required && <span className="text-red-500 ml-0.5">*</span>}
      </label>
      {tooltip && (
        <span title={tooltip} className="cursor-help text-gray-400 hover:text-gray-600">
          <HelpCircle className="h-3.5 w-3.5" />
        </span>
      )}
    </div>
  );
}

function FieldError({ message }: { message?: string }) {
  if (!message) return null;
  return <p className="mt-1 text-xs text-red-600">{message}</p>;
}

// Tag / keyword input
function TagInput({
  value,
  onChange,
  placeholder,
}: {
  value: string[];
  onChange: (v: string[]) => void;
  placeholder?: string;
}) {
  const [input, setInput] = useState('');
  const inputRef = useRef<HTMLInputElement>(null);

  const addTags = useCallback(
    (raw: string) => {
      const tags = raw
        .split(',')
        .map(t => t.trim())
        .filter(Boolean);
      onChange([...new Set([...value, ...tags])]);
    },
    [value, onChange],
  );

  return (
    <div
      className="flex flex-wrap gap-1.5 rounded-md border border-input bg-input-background px-2 py-2 min-h-[2.25rem] cursor-text focus-within:ring-[3px] focus-within:ring-ring/50 focus-within:border-ring transition-[color,box-shadow]"
      onClick={() => inputRef.current?.focus()}
    >
      {value.map(tag => (
        <span
          key={tag}
          className="inline-flex items-center gap-1 rounded-full bg-[#003087]/10 px-2.5 py-0.5 text-xs font-medium text-[#003087]"
        >
          {tag}
          <button
            type="button"
            onClick={e => { e.stopPropagation(); onChange(value.filter(t => t !== tag)); }}
            className="hover:text-[#002060] transition-colors"
            aria-label={`Remove ${tag}`}
          >
            <X className="h-3 w-3" />
          </button>
        </span>
      ))}
      <input
        ref={inputRef}
        className="flex-1 min-w-[100px] bg-transparent text-sm outline-none placeholder:text-muted-foreground"
        placeholder={value.length === 0 ? placeholder : ''}
        value={input}
        onChange={e => setInput(e.target.value)}
        onKeyDown={e => {
          if ((e.key === 'Enter' || e.key === ',') && input.trim()) {
            e.preventDefault();
            addTags(input);
            setInput('');
          }
          if (e.key === 'Backspace' && !input && value.length > 0) {
            onChange(value.slice(0, -1));
          }
        }}
        onBlur={() => {
          if (input.trim()) { addTags(input); setInput(''); }
        }}
      />
    </div>
  );
}

// Popover-based multi-select
function MultiSelect({
  options,
  selected,
  onChange,
  placeholder,
}: {
  options: { value: string; label: string }[];
  selected: string[];
  onChange: (v: string[]) => void;
  placeholder?: string;
}) {
  const toggle = (value: string) => {
    onChange(
      selected.includes(value)
        ? selected.filter(v => v !== value)
        : [...selected, value],
    );
  };

  return (
    <Popover>
      <PopoverTrigger asChild>
        <button
          type="button"
          className="flex min-h-[2.25rem] w-full flex-wrap items-center gap-1.5 rounded-md border border-input bg-input-background px-3 py-1.5 text-sm transition-[color,box-shadow] focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:border-ring text-left"
        >
          {selected.length === 0 ? (
            <span className="text-muted-foreground">{placeholder ?? 'Select…'}</span>
          ) : (
            selected.map(v => (
              <span
                key={v}
                className="inline-flex items-center gap-1 rounded-full bg-[#003087]/10 px-2.5 py-0.5 text-xs font-medium text-[#003087]"
              >
                {options.find(o => o.value === v)?.label ?? v}
                <span
                  role="button"
                  aria-label={`Remove ${v}`}
                  onClick={e => { e.stopPropagation(); toggle(v); }}
                  className="hover:text-[#002060] cursor-pointer"
                >
                  <X className="h-3 w-3" />
                </span>
              </span>
            ))
          )}
          <ChevronDown className="ml-auto h-4 w-4 shrink-0 text-gray-400" />
        </button>
      </PopoverTrigger>
      <PopoverContent className="w-64 p-2 max-h-60 overflow-y-auto" align="start">
        {options.map(opt => (
          <label
            key={opt.value}
            className="flex cursor-pointer items-center gap-2.5 rounded px-2 py-1.5 hover:bg-accent text-sm"
          >
            <Checkbox
              checked={selected.includes(opt.value)}
              onCheckedChange={() => toggle(opt.value)}
            />
            {opt.label}
          </label>
        ))}
      </PopoverContent>
    </Popover>
  );
}

// Skill multi-select with type badges
function SkillSelect({
  skills,
  selected,
  onChange,
}: {
  skills: StudioSkill[];
  selected: string[];
  onChange: (v: string[]) => void;
}) {
  const toggle = (id: string) => {
    onChange(selected.includes(id) ? selected.filter(v => v !== id) : [...selected, id]);
  };

  const skillTypeColour: Record<string, string> = {
    framework: 'bg-blue-50 text-blue-700 ring-blue-600/20',
    procedure: 'bg-purple-50 text-purple-700 ring-purple-600/20',
    template: 'bg-amber-50 text-amber-700 ring-amber-600/20',
  };

  return (
    <div className="rounded-md border border-gray-200 overflow-hidden">
      <div className="max-h-52 overflow-y-auto divide-y divide-gray-100">
        {skills.length === 0 ? (
          <p className="px-4 py-3 text-sm text-gray-400 italic">No skills available.</p>
        ) : (
          skills.map(skill => (
            <label
              key={skill.id}
              className={[
                'flex cursor-pointer items-center gap-3 px-4 py-3 transition-colors',
                selected.includes(skill.id) ? 'bg-[#003087]/5' : 'hover:bg-gray-50',
              ].join(' ')}
            >
              <Checkbox
                checked={selected.includes(skill.id)}
                onCheckedChange={() => toggle(skill.id)}
              />
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-gray-800 truncate">{skill.name}</p>
                <p className="text-xs text-gray-400 truncate">{skill.filename}</p>
              </div>
              <span
                className={[
                  'shrink-0 inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-medium ring-1 ring-inset',
                  skillTypeColour[skill.skillType] ?? 'bg-gray-50 text-gray-600 ring-gray-600/20',
                ].join(' ')}
              >
                {skill.skillType}
              </span>
            </label>
          ))
        )}
      </div>
      {selected.length > 0 && (
        <div className="border-t border-gray-100 bg-gray-50 px-4 py-2 text-xs text-gray-500">
          {selected.length} skill{selected.length !== 1 ? 's' : ''} selected
        </div>
      )}
    </div>
  );
}

// YAML preview / edit modal
function YamlModal({
  initialYaml,
  filename,
  onClose,
  onUpload,
  uploading,
  uploadResult,
}: {
  initialYaml: string;
  filename: string;
  onClose: () => void;
  onUpload: (content: string) => void;
  uploading: boolean;
  uploadResult: { success: boolean; agentName?: string; error?: string; details?: string[] } | null;
}) {
  const [editedYaml, setEditedYaml] = useState(initialYaml);
  const [mode, setMode] = useState<'preview' | 'edit'>('preview');
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard.writeText(editedYaml).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    });
  };

  return (
    <Dialog open onOpenChange={open => { if (!open) onClose(); }}>
      <DialogContent className="sm:max-w-3xl max-h-[90vh] flex flex-col gap-4">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-[#003087]" />
            Generated YAML
          </DialogTitle>
        </DialogHeader>

        {/* Tab bar */}
        <div className="flex gap-1 rounded-lg bg-gray-100 p-1 self-start">
          {(['preview', 'edit'] as const).map(m => (
            <button
              key={m}
              onClick={() => setMode(m)}
              className={[
                'rounded-md px-3 py-1.5 text-xs font-medium transition-colors capitalize',
                mode === m
                  ? 'bg-white text-gray-800 shadow-sm'
                  : 'text-gray-500 hover:text-gray-700',
              ].join(' ')}
            >
              {m === 'preview' ? 'Preview' : 'Edit manually'}
            </button>
          ))}
        </div>

        {/* Content */}
        <div className="flex-1 min-h-0 overflow-auto rounded-lg border border-gray-200">
          {mode === 'preview' ? (
            <SyntaxHighlighter
              language="yaml"
              style={githubGist}
              showLineNumbers
              lineNumberStyle={{ color: '#adb5bd', fontSize: '11px', minWidth: '2.5em' }}
              customStyle={{ margin: 0, padding: '16px', background: 'transparent', fontSize: '12px' }}
            >
              {editedYaml}
            </SyntaxHighlighter>
          ) : (
            <textarea
              className="w-full h-full min-h-72 resize-none bg-gray-50 p-4 font-mono text-xs text-gray-800 outline-none"
              value={editedYaml}
              onChange={e => setEditedYaml(e.target.value)}
              spellCheck={false}
            />
          )}
        </div>

        {/* Upload result */}
        {uploadResult && (
          <div
            className={[
              'rounded-lg border px-4 py-3 text-sm',
              uploadResult.success
                ? 'border-green-200 bg-green-50 text-green-800'
                : 'border-red-200 bg-red-50 text-red-700',
            ].join(' ')}
          >
            {uploadResult.success ? (
              <span>
                <strong>{uploadResult.agentName}</strong> uploaded and activated successfully.
              </span>
            ) : (
              <>
                <p>{uploadResult.error}</p>
                {uploadResult.details && uploadResult.details.length > 0 && (
                  <ul className="mt-1 list-inside list-disc text-xs space-y-0.5">
                    {uploadResult.details.map((d, i) => <li key={i}>{d}</li>)}
                  </ul>
                )}
              </>
            )}
          </div>
        )}

        {/* Actions */}
        <div className="flex flex-wrap items-center gap-2 pt-1 border-t border-gray-100">
          <button
            onClick={handleCopy}
            className="flex items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs text-gray-600 hover:bg-gray-50 transition-colors"
          >
            {copied ? <Check className="h-3.5 w-3.5 text-green-600" /> : <Copy className="h-3.5 w-3.5" />}
            {copied ? 'Copied' : 'Copy'}
          </button>
          <button
            onClick={() => downloadFile(editedYaml, filename, 'application/x-yaml')}
            className="flex items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs text-gray-600 hover:bg-gray-50 transition-colors"
          >
            <Download className="h-3.5 w-3.5" />
            Download YAML
          </button>
          <div className="flex-1" />
          {!uploadResult?.success && (
            <Button
              onClick={() => onUpload(editedYaml)}
              disabled={uploading}
              className="bg-[#003087] hover:bg-[#002060] text-white"
            >
              {uploading ? (
                <><Loader2 className="h-4 w-4 animate-spin" /> Uploading…</>
              ) : (
                <><Rocket className="h-4 w-4" /> Upload & Activate</>
              )}
            </Button>
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

const DEFAULT_FORM: FormState = {
  name: '',
  description: '',
  version: 'v1.0',
  triggerDocumentUpload: true,
  documentTypes: [],
  auditTypes: [],
  keywords: [],
  systemPrompt: '',
  tone: 'professional',
  selectedSkills: [],
  temperature: 0.7,
  maxTokens: 1500,
};

export function AgentBuilder({ onUploadSuccess }: Props) {
  const [form, setForm] = useState<FormState>(DEFAULT_FORM);
  const [errors, setErrors] = useState<ValidationErrors>({});
  const [skills, setSkills] = useState<StudioSkill[]>([]);
  const [loadingSkills, setLoadingSkills] = useState(true);

  // YAML modal state
  const [showYaml, setShowYaml] = useState(false);
  const [generatedYaml, setGeneratedYaml] = useState('');
  const [uploading, setUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState<{
    success: boolean; agentName?: string; error?: string; details?: string[];
  } | null>(null);

  // Test mode state
  const [testing, setTesting] = useState(false);
  const [testOutput, setTestOutput] = useState<string | null>(null);

  const set = useCallback(
    <K extends keyof FormState>(key: K, value: FormState[K]) => {
      setForm(prev => ({ ...prev, [key]: value }));
      setErrors(prev => { const next = { ...prev }; delete next[key]; return next; });
    },
    [],
  );

  // Fetch available skills on mount
  useEffect(() => {
    studioService
      .getSkills()
      .then(data => setSkills(data))
      .catch(() => {})
      .finally(() => setLoadingSkills(false));
  }, []);

  const handleGenerateYaml = () => {
    const errs = validate(form);
    if (Object.keys(errs).length > 0) {
      setErrors(errs);
      return;
    }
    setUploadResult(null);
    setGeneratedYaml(buildYaml(form, skills));
    setShowYaml(true);
  };

  const handleUploadYaml = async (content: string) => {
    setUploading(true);
    try {
      const file = new File(
        [content],
        `${toAgentId(form.name)}.yaml`,
        { type: 'application/x-yaml' },
      );
      const result = await studioService.uploadAgent(file);
      setUploadResult({
        success: result.success,
        agentName: result.agentName,
        error: result.error,
        details: result.details,
      });
      if (result.success) onUploadSuccess?.();
    } finally {
      setUploading(false);
    }
  };

  const handleTest = async () => {
    const errs = validate(form);
    if (Object.keys(errs).length > 0) { setErrors(errs); return; }

    setTesting(true);
    setTestOutput(null);
    try {
      // POST to the test endpoint with the generated config
      const yamlContent = buildYaml(form, skills);
      const res = await fetch('/api/agents/test', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({ yaml: yamlContent, sample_context: 'This is a sample audit document for testing.' }),
      });
      const data = await res.json();
      setTestOutput(
        data.response ?? data.output ?? JSON.stringify(data, null, 2),
      );
    } catch {
      setTestOutput('Test endpoint not available. Generate and upload the agent first.');
    } finally {
      setTesting(false);
    }
  };

  // Auto-bump version when name changes (only if still default)
  const agentId = toAgentId(form.name);

  return (
    <div className="mx-auto max-w-3xl space-y-5 pb-10">
      {/* ── 1. Basic Info ── */}
      <SectionCard
        number={1}
        icon={<Settings2 className="h-4 w-4" />}
        title="Basic Information"
        hint="Give your agent a clear, descriptive name"
      >
        <div className="grid grid-cols-[1fr_auto] gap-4 items-start">
          <div>
            <FieldLabel label="Agent Name" required />
            <Input
              placeholder="e.g. Compliance Gap Detector"
              value={form.name}
              onChange={e => set('name', e.target.value)}
              aria-invalid={!!errors.name}
            />
            <FieldError message={errors.name} />
            {form.name && (
              <p className="mt-1 text-[11px] text-gray-400">ID: {agentId}</p>
            )}
          </div>
          <div className="pt-6">
            <span className="inline-flex items-center rounded-full bg-gray-100 px-3 py-1 text-xs font-medium text-gray-600">
              {form.version}
            </span>
          </div>
        </div>

        <div>
          <FieldLabel label="Description" tooltip="Shown in the agent list — keep it to one sentence" />
          <Textarea
            placeholder="Briefly describe what this agent does…"
            value={form.description}
            onChange={e => set('description', e.target.value)}
            className="min-h-[4rem]"
          />
        </div>
      </SectionCard>

      {/* ── 2. Triggers ── */}
      <SectionCard
        number={2}
        icon={<Zap className="h-4 w-4" />}
        title="When should this agent activate?"
        hint="Choose the events and conditions that will trigger this agent"
      >
        <div className="flex items-start gap-3 rounded-lg border border-gray-200 bg-gray-50 px-4 py-3">
          <Checkbox
            id="triggerDocUpload"
            checked={form.triggerDocumentUpload}
            onCheckedChange={v => set('triggerDocumentUpload', !!v)}
          />
          <div>
            <label htmlFor="triggerDocUpload" className="text-sm font-medium text-gray-800 cursor-pointer">
              Document uploaded to Evidence Vault
            </label>
            <p className="text-xs text-gray-500 mt-0.5">
              Fires when a new document is added to any audit you have access to.
            </p>
          </div>
        </div>
        <FieldError message={errors.triggers} />

        {form.triggerDocumentUpload && (
          <div className="space-y-4 pl-7 border-l-2 border-[#003087]/20 ml-1">
            <div>
              <FieldLabel
                label="Specific document types"
                tooltip="Leave empty to match all document types"
              />
              <MultiSelect
                options={DOCUMENT_TYPES}
                selected={form.documentTypes}
                onChange={v => set('documentTypes', v)}
                placeholder="All document types"
              />
            </div>

            <div>
              <FieldLabel
                label="Specific audit types"
                tooltip="Leave empty to match all audit types"
              />
              <MultiSelect
                options={AUDIT_TYPES}
                selected={form.auditTypes}
                onChange={v => set('auditTypes', v)}
                placeholder="All audit types"
              />
            </div>

            <div>
              <FieldLabel
                label="Keywords (optional)"
                tooltip="Agent activates only when these words appear in the document name or description"
              />
              <TagInput
                value={form.keywords}
                onChange={v => set('keywords', v)}
                placeholder="Type a keyword and press Enter or comma…"
              />
              {form.keywords.length === 0 && (
                <p className="mt-1 text-xs text-gray-400">
                  e.g. "compliance", "reconciliation", "approval"
                </p>
              )}
            </div>
          </div>
        )}
      </SectionCard>

      {/* ── 3. Prompt & Tone ── */}
      <SectionCard
        number={3}
        icon={<Sparkles className="h-4 w-4" />}
        title="What should it do?"
        hint="Describe the agent's task in plain English — be specific"
      >
        <div>
          <div className="flex items-center justify-between mb-1.5">
            <FieldLabel label="System Prompt" required />
            <Popover>
              <PopoverTrigger asChild>
                <button className="flex items-center gap-1 text-xs text-[#003087] hover:underline">
                  <Plus className="h-3 w-3" /> Example prompts
                </button>
              </PopoverTrigger>
              <PopoverContent className="w-80 p-3 space-y-2" align="end">
                <p className="text-xs font-semibold text-gray-600 mb-1">
                  Click an example to use it
                </p>
                {PROMPT_EXAMPLES.map((ex, i) => (
                  <button
                    key={i}
                    className="w-full rounded-md border border-gray-200 bg-gray-50 px-3 py-2 text-left text-xs text-gray-700 hover:bg-[#003087]/5 hover:border-[#003087]/30 transition-colors"
                    onClick={() => set('systemPrompt', ex)}
                  >
                    {ex.slice(0, 100)}…
                  </button>
                ))}
              </PopoverContent>
            </Popover>
          </div>
          <Textarea
            placeholder="Describe what the agent should analyse, look for, or produce…"
            value={form.systemPrompt}
            onChange={e => set('systemPrompt', e.target.value)}
            className="min-h-[8rem]"
            aria-invalid={!!errors.systemPrompt}
          />
          <FieldError message={errors.systemPrompt} />
          <p className="mt-1.5 text-xs text-gray-400">
            Tip: Include what to focus on, what to flag, and what output format is expected.
          </p>
        </div>

        <div>
          <FieldLabel label="Response tone" tooltip="Adjusts the writing style appended to your prompt" />
          <div className="grid grid-cols-3 gap-2">
            {TONE_OPTIONS.map(opt => (
              <button
                key={opt.id}
                type="button"
                onClick={() => set('tone', opt.id)}
                className={[
                  'flex flex-col items-start rounded-lg border px-3 py-2.5 text-left transition-all',
                  form.tone === opt.id
                    ? 'border-[#003087] bg-[#003087]/5 ring-1 ring-[#003087]/30'
                    : 'border-gray-200 hover:border-gray-300 hover:bg-gray-50',
                ].join(' ')}
              >
                <span
                  className={`text-sm font-medium ${form.tone === opt.id ? 'text-[#003087]' : 'text-gray-700'}`}
                >
                  {opt.label}
                </span>
                <span className="text-[11px] text-gray-500 mt-0.5 leading-tight">
                  {opt.hint}
                </span>
              </button>
            ))}
          </div>
        </div>
      </SectionCard>

      {/* ── 4. Knowledge ── */}
      <SectionCard
        number={4}
        icon={<BookOpen className="h-4 w-4" />}
        title="What knowledge should it use?"
        hint="Select skills the agent can reference when analysing documents"
      >
        {loadingSkills ? (
          <div className="flex items-center gap-2 text-sm text-gray-400 py-2">
            <Loader2 className="h-4 w-4 animate-spin" /> Loading skills…
          </div>
        ) : (
          <SkillSelect
            skills={skills}
            selected={form.selectedSkills}
            onChange={v => set('selectedSkills', v)}
          />
        )}
        {form.selectedSkills.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {form.selectedSkills.map(id => {
              const skill = skills.find(s => s.id === id);
              return skill ? (
                <Badge key={id} variant="secondary" className="gap-1 text-xs">
                  {skill.name}
                </Badge>
              ) : null;
            })}
          </div>
        )}
      </SectionCard>

      {/* ── 5. Model Settings ── */}
      <SectionCard
        number={5}
        icon={<Settings2 className="h-4 w-4" />}
        title="Model Settings"
        hint="Fine-tune how the AI generates responses — defaults work well for most cases"
      >
        <div className="space-y-6">
          {/* Temperature */}
          <div>
            <div className="flex items-center justify-between mb-3">
              <FieldLabel
                label="Temperature"
                tooltip="Controls randomness. Lower = more consistent; Higher = more creative."
              />
              <span className="text-sm font-mono font-medium text-[#003087]">
                {form.temperature.toFixed(1)}
              </span>
            </div>
            <Slider
              min={0}
              max={100}
              step={5}
              value={[Math.round(form.temperature * 100)]}
              onValueChange={([v]) => set('temperature', v / 100)}
            />
            <div className="flex justify-between mt-1.5 text-[11px] text-gray-400">
              <span>0.0 — Consistent</span>
              <span>0.5 — Balanced</span>
              <span>1.0 — Creative</span>
            </div>
          </div>

          {/* Max tokens */}
          <div>
            <div className="flex items-center justify-between mb-3">
              <FieldLabel
                label="Max tokens"
                tooltip="Maximum length of the agent's response. 1 token ≈ 4 characters."
              />
              <span className="text-sm font-mono font-medium text-[#003087]">
                {form.maxTokens.toLocaleString()}
              </span>
            </div>
            <Slider
              min={500}
              max={4000}
              step={100}
              value={[form.maxTokens]}
              onValueChange={([v]) => set('maxTokens', v)}
            />
            <div className="flex justify-between mt-1.5 text-[11px] text-gray-400">
              <span>500 — Brief</span>
              <span>2 000 — Standard</span>
              <span>4 000 — Detailed</span>
            </div>
          </div>
        </div>
      </SectionCard>

      {/* ── Test output ── */}
      {testOutput && (
        <div className="rounded-xl border border-gray-200 bg-gray-50 p-4">
          <p className="text-xs font-semibold uppercase tracking-wider text-gray-500 mb-2">
            Test Output
          </p>
          <pre className="text-xs text-gray-700 whitespace-pre-wrap leading-relaxed">
            {testOutput}
          </pre>
        </div>
      )}

      {/* ── Actions ── */}
      <div className="flex flex-wrap items-center gap-3 pt-2">
        <Button
          variant="outline"
          onClick={handleTest}
          disabled={testing}
          className="gap-2"
        >
          {testing ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <FlaskConical className="h-4 w-4" />
          )}
          Test Agent
        </Button>

        <Button
          onClick={handleGenerateYaml}
          className="bg-[#003087] hover:bg-[#002060] text-white gap-2"
        >
          <Sparkles className="h-4 w-4" />
          Generate YAML &amp; Preview
        </Button>
      </div>

      {/* ── YAML Preview Modal ── */}
      {showYaml && (
        <YamlModal
          initialYaml={generatedYaml}
          filename={`${agentId}.yaml`}
          onClose={() => setShowYaml(false)}
          onUpload={handleUploadYaml}
          uploading={uploading}
          uploadResult={uploadResult}
        />
      )}
    </div>
  );
}
