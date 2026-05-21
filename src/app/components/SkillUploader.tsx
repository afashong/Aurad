import { useCallback, useRef, useState } from 'react';
import { Light as SyntaxHighlighter } from 'react-syntax-highlighter';
import jsonLang from 'react-syntax-highlighter/dist/esm/languages/hljs/json';
import markdownLang from 'react-syntax-highlighter/dist/esm/languages/hljs/markdown';
import { githubGist } from 'react-syntax-highlighter/dist/esm/styles/hljs';
import {
  BookOpen, CheckCircle2, FileCode2, FileText,
  Loader2, Upload, X, XCircle,
} from 'lucide-react';
import { Alert, AlertDescription, AlertTitle } from './ui/alert';
import { studioService } from '../../services/studio.service';

SyntaxHighlighter.registerLanguage('json', jsonLang);
SyntaxHighlighter.registerLanguage('markdown', markdownLang);

// ─── constants ────────────────────────────────────────────────────────────────

const MAX_FILE_BYTES = 5 * 1024 * 1024; // 5 MB

type SkillType = 'framework' | 'procedure' | 'template';

const SKILL_TYPES: { value: SkillType; label: string; icon: React.ElementType; hint: string }[] = [
  { value: 'framework', label: 'Framework',  icon: BookOpen,   hint: '.json — audit standards & reference docs' },
  { value: 'procedure', label: 'Procedure',  icon: FileText,   hint: '.md — step-by-step procedural guides' },
  { value: 'template',  label: 'Template',   icon: FileCode2,  hint: '.json — structured output templates' },
];

const CATEGORIES = [
  'Audit Standards',
  'Risk Assessment',
  'Compliance',
  'Evidence Collection',
  'Report Templates',
  'Control Testing',
  'Sampling Procedures',
  'Financial Controls',
  'HR & Payroll',
  'IT General Controls',
  'Other',
];

// ─── helpers ──────────────────────────────────────────────────────────────────

function detectSkillType(file: File): SkillType {
  const name = file.name.toLowerCase();
  const rel = ((file as any).webkitRelativePath as string | undefined)?.toLowerCase() ?? name;

  if (rel.includes('framework') || name.startsWith('fw_') || name.startsWith('framework_')) return 'framework';
  if (rel.includes('procedure') || name.startsWith('proc_') || name.startsWith('procedure_')) return 'procedure';
  if (rel.includes('template')  || name.startsWith('tmpl_') || name.startsWith('template_'))  return 'template';

  // Default by extension
  if (name.endsWith('.md')) return 'procedure';
  return 'framework'; // .json defaults to framework
}

function validateFile(file: File): string | null {
  const name = file.name.toLowerCase();
  if (!name.endsWith('.json') && !name.endsWith('.md')) {
    return 'Only .json and .md files are accepted.';
  }
  if (file.size > MAX_FILE_BYTES) {
    return `File too large (${(file.size / (1024 * 1024)).toFixed(1)} MB). Maximum is 5 MB.`;
  }
  return null;
}

function validateJson(content: string): string | null {
  try {
    JSON.parse(content);
    return null;
  } catch (err: any) {
    return err?.message ?? 'Invalid JSON syntax.';
  }
}

function formatJson(content: string): string {
  try {
    return JSON.stringify(JSON.parse(content), null, 2);
  } catch {
    return content;
  }
}

function fmtBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

// ─── state machine ────────────────────────────────────────────────────────────

type UploadState =
  | { status: 'idle' }
  | { status: 'ready'; file: File; content: string; lang: 'json' | 'markdown' }
  | { status: 'uploading' }
  | { status: 'success'; skillId: string; skillName: string }
  | { status: 'error'; message: string };

// ─── component ────────────────────────────────────────────────────────────────

interface Props {
  onUploadSuccess: () => void;
}

export function SkillUploader({ onUploadSuccess }: Props) {
  const [state, setState] = useState<UploadState>({ status: 'idle' });
  const [isDragging, setIsDragging] = useState(false);
  const [skillType, setSkillType] = useState<SkillType>('framework');
  const [category, setCategory] = useState('');
  const inputRef = useRef<HTMLInputElement>(null);

  const processFile = useCallback((file: File) => {
    const fileError = validateFile(file);
    if (fileError) {
      setState({ status: 'error', message: fileError });
      return;
    }

    const isJson = file.name.toLowerCase().endsWith('.json');

    const reader = new FileReader();
    reader.onload = (e) => {
      const raw = e.target?.result as string;

      if (isJson) {
        const jsonError = validateJson(raw);
        if (jsonError) {
          setState({ status: 'error', message: `JSON syntax error: ${jsonError}` });
          return;
        }
      }

      // Auto-detect and pre-fill skill type, allow user to override
      setSkillType(detectSkillType(file));
      setState({
        status: 'ready',
        file,
        content: isJson ? formatJson(raw) : raw,
        lang: isJson ? 'json' : 'markdown',
      });
    };
    reader.readAsText(file);
  }, []);

  const handleDrop = useCallback(
    (e: React.DragEvent<HTMLDivElement>) => {
      e.preventDefault();
      setIsDragging(false);
      const file = e.dataTransfer.files[0];
      if (file) processFile(file);
    },
    [processFile],
  );

  const handleFileInput = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0];
      if (file) processFile(file);
      e.target.value = '';
    },
    [processFile],
  );

  const handleUpload = async () => {
    if (state.status !== 'ready') return;
    if (!category) {
      setState({ status: 'error', message: 'Please select a category before uploading.' });
      return;
    }

    const { file } = state;
    setState({ status: 'uploading' });

    const result = await studioService.uploadSkill(file, { skillType, category });

    if (result.success && result.skillId) {
      setState({
        status: 'success',
        skillId: result.skillId,
        skillName: result.skillName ?? file.name,
      });
      onUploadSuccess();
    } else {
      setState({ status: 'error', message: result.error ?? 'Upload failed. Please try again.' });
    }
  };

  const reset = () => {
    setState({ status: 'idle' });
    setIsDragging(false);
    setSkillType('framework');
    setCategory('');
  };

  const isUploading = state.status === 'uploading';

  return (
    <div className="flex flex-col gap-4">

      {/* ── Drop zone ── */}
      {(state.status === 'idle' || state.status === 'error') && (
        <div
          role="button"
          tabIndex={0}
          aria-label="Drop zone for skill file"
          onClick={() => inputRef.current?.click()}
          onKeyDown={(e) => e.key === 'Enter' && inputRef.current?.click()}
          onDragOver={(e) => { e.preventDefault(); setIsDragging(true); }}
          onDragEnter={(e) => { e.preventDefault(); setIsDragging(true); }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleDrop}
          className={[
            'flex flex-col items-center justify-center gap-3 rounded-xl border-2 border-dashed',
            'cursor-pointer px-6 py-12 text-center transition-colors select-none',
            isDragging
              ? 'border-[#003087] bg-[#003087]/5'
              : 'border-gray-300 hover:border-[#003087]/50 hover:bg-gray-50',
          ].join(' ')}
        >
          <Upload className={`h-10 w-10 ${isDragging ? 'text-[#003087]' : 'text-gray-400'}`} />
          <div>
            <p className="text-sm font-medium text-gray-700">
              {isDragging ? 'Release to load file' : 'Drag & drop a skill file'}
            </p>
            <p className="mt-1 text-xs text-gray-500">.json or .md · max 5 MB</p>
          </div>

          {/* Accepted types hint */}
          <div className="flex items-center gap-3 mt-1">
            {SKILL_TYPES.map(({ value, label, icon: Icon }) => (
              <span key={value} className="flex items-center gap-1 text-xs text-gray-400">
                <Icon className="h-3 w-3" />
                {label}
              </span>
            ))}
          </div>

          <span className="rounded-md border border-gray-200 bg-white px-3 py-1.5 text-xs font-medium text-gray-600 shadow-sm hover:bg-gray-50">
            Browse files
          </span>
          <input
            ref={inputRef}
            type="file"
            accept=".json,.md"
            className="hidden"
            onChange={handleFileInput}
          />
        </div>
      )}

      {/* ── Error alert ── */}
      {state.status === 'error' && (
        <Alert className="border-red-200 bg-red-50">
          <XCircle className="h-4 w-4 text-red-600" />
          <AlertTitle className="text-red-800">Cannot upload</AlertTitle>
          <AlertDescription className="text-red-700">{state.message}</AlertDescription>
        </Alert>
      )}

      {/* ── Preview + configuration card ── */}
      {state.status === 'ready' && (
        <div className="overflow-hidden rounded-xl border border-gray-200 bg-white shadow-sm">

          {/* File header */}
          <div className="flex items-center justify-between border-b border-gray-100 bg-gray-50 px-4 py-3">
            <div className="flex items-center gap-2">
              {state.lang === 'json'
                ? <FileCode2 className="h-4 w-4 text-[#003087]" />
                : <FileText  className="h-4 w-4 text-[#00A651]" />
              }
              <span className="text-sm font-medium text-gray-800">{state.file.name}</span>
              <span className="rounded-full bg-gray-200 px-2 py-0.5 text-xs text-gray-500">
                {fmtBytes(state.file.size)}
              </span>
              {/* Auto-detected type badge */}
              <span className="rounded-full bg-[#003087]/10 px-2 py-0.5 text-xs font-medium text-[#003087]">
                auto-detected: {skillType}
              </span>
            </div>
            <button
              onClick={reset}
              className="rounded p-1 text-gray-400 hover:bg-gray-200 hover:text-gray-600 transition-colors"
              aria-label="Remove file"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          {/* Syntax-highlighted preview (capped at 300 lines) */}
          <div className="max-h-64 overflow-auto text-xs border-b border-gray-100">
            <SyntaxHighlighter
              language={state.lang}
              style={githubGist}
              showLineNumbers
              lineNumberStyle={{ color: '#adb5bd', fontSize: '11px', minWidth: '2.5em' }}
              customStyle={{ margin: 0, padding: '12px 16px', background: 'transparent' }}
            >
              {state.content.split('\n').slice(0, 300).join('\n')}
            </SyntaxHighlighter>
          </div>
          {state.content.split('\n').length > 300 && (
            <p className="px-4 py-2 text-xs text-gray-400 border-b border-gray-100 bg-gray-50">
              Preview truncated — showing first 300 lines of {state.content.split('\n').length.toLocaleString()}
            </p>
          )}

          {/* Configuration */}
          <div className="px-4 py-4 space-y-4">

            {/* Skill type selector */}
            <div>
              <p className="text-xs font-medium text-gray-700 mb-2">Skill Type</p>
              <div className="flex gap-2">
                {SKILL_TYPES.map(({ value, label, icon: Icon, hint }) => (
                  <button
                    key={value}
                    type="button"
                    onClick={() => setSkillType(value)}
                    title={hint}
                    className={[
                      'flex-1 flex flex-col items-center gap-1.5 rounded-lg border px-3 py-2.5 text-xs font-medium transition-all',
                      skillType === value
                        ? 'border-[#003087] bg-[#003087]/5 text-[#003087]'
                        : 'border-gray-200 text-gray-500 hover:border-gray-300 hover:bg-gray-50',
                    ].join(' ')}
                  >
                    <Icon className="h-4 w-4" />
                    {label}
                  </button>
                ))}
              </div>
              <p className="mt-1.5 text-[11px] text-gray-400">
                {SKILL_TYPES.find((t) => t.value === skillType)?.hint}
              </p>
            </div>

            {/* Category dropdown */}
            <div>
              <label className="block text-xs font-medium text-gray-700 mb-1">
                Category <span className="text-red-500">*</span>
              </label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className={[
                  'w-full rounded-lg border px-3 py-2 text-sm bg-white',
                  'focus:outline-none focus:ring-2 focus:ring-[#003087]/20 focus:border-[#003087]/40',
                  !category ? 'text-gray-400' : 'text-gray-800',
                  'border-gray-200',
                ].join(' ')}
              >
                <option value="" disabled>Select a category…</option>
                {CATEGORIES.map((cat) => (
                  <option key={cat} value={cat}>{cat}</option>
                ))}
              </select>
            </div>
          </div>

          {/* Upload action */}
          <div className="flex items-center justify-end gap-3 border-t border-gray-100 px-4 py-3">
            <button
              onClick={reset}
              className="text-sm text-gray-500 hover:text-gray-700 transition-colors"
            >
              Cancel
            </button>
            <button
              onClick={handleUpload}
              disabled={isUploading || !category}
              className={[
                'flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium text-white',
                'bg-[#003087] hover:bg-[#002060] transition-colors',
                'disabled:opacity-50 disabled:cursor-not-allowed',
              ].join(' ')}
            >
              <Upload className="h-4 w-4" />
              Upload Skill
            </button>
          </div>
        </div>
      )}

      {/* ── Uploading state ── */}
      {state.status === 'uploading' && (
        <div className="flex items-center justify-center gap-3 rounded-xl border border-gray-200 bg-gray-50 py-10">
          <Loader2 className="h-6 w-6 animate-spin text-[#003087]" />
          <span className="text-sm text-gray-600">Uploading skill…</span>
        </div>
      )}

      {/* ── Success ── */}
      {state.status === 'success' && (
        <div className="flex flex-col gap-3">
          <Alert className="border-green-200 bg-green-50">
            <CheckCircle2 className="h-4 w-4 text-green-600" />
            <AlertTitle className="text-green-800">Skill uploaded successfully</AlertTitle>
            <AlertDescription className="text-green-700">
              <span className="font-medium">{state.skillName}</span> has been registered and is
              now available to agents that load it.
            </AlertDescription>
          </Alert>
          <button
            onClick={reset}
            className="self-start text-sm text-[#003087] hover:underline transition-colors"
          >
            Upload another skill
          </button>
        </div>
      )}
    </div>
  );
}
