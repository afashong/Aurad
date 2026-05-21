import { useCallback, useRef, useState } from 'react';
import yaml from 'js-yaml';
import { Light as SyntaxHighlighter } from 'react-syntax-highlighter';
import yamlLang from 'react-syntax-highlighter/dist/esm/languages/hljs/yaml';
import { githubGist } from 'react-syntax-highlighter/dist/esm/styles/hljs';
import {
  CheckCircle2,
  FileCode2,
  Loader2,
  Upload,
  X,
  XCircle,
} from 'lucide-react';
import { Alert, AlertDescription, AlertTitle } from './ui/alert';
import { studioService } from '../../services/studio.service';

SyntaxHighlighter.registerLanguage('yaml', yamlLang);

const MAX_FILE_BYTES = 1024 * 1024; // 1 MB

interface Props {
  onUploadSuccess: () => void;
}

type UploadState =
  | { status: 'idle' }
  | { status: 'ready'; file: File; content: string }
  | { status: 'uploading' }
  | { status: 'success'; agentId: string; agentName: string }
  | { status: 'error'; message: string; details?: string[] };

function validateFile(file: File): string | null {
  const name = file.name.toLowerCase();
  if (!name.endsWith('.yaml') && !name.endsWith('.yml')) {
    return 'Only .yaml and .yml files are accepted.';
  }
  if (file.size > MAX_FILE_BYTES) {
    return `File is too large (${(file.size / 1024).toFixed(0)} KB). Maximum is 1 MB.`;
  }
  return null;
}

function parseYamlContent(content: string): string | null {
  try {
    yaml.load(content);
    return null;
  } catch (err: any) {
    return err?.message ?? 'Invalid YAML syntax.';
  }
}

export function AgentUploader({ onUploadSuccess }: Props) {
  const [state, setState] = useState<UploadState>({ status: 'idle' });
  const [isDragging, setIsDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const processFile = useCallback((file: File) => {
    const fileError = validateFile(file);
    if (fileError) {
      setState({ status: 'error', message: fileError });
      return;
    }

    const reader = new FileReader();
    reader.onload = (e) => {
      const content = e.target?.result as string;
      const yamlError = parseYamlContent(content);
      if (yamlError) {
        setState({ status: 'error', message: `YAML syntax error: ${yamlError}` });
        return;
      }
      setState({ status: 'ready', file, content });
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
      // reset so the same file can be re-selected after clearing
      e.target.value = '';
    },
    [processFile],
  );

  const handleUpload = async () => {
    if (state.status !== 'ready') return;
    const { file } = state;

    setState({ status: 'uploading' });
    const result = await studioService.uploadAgent(file);

    if (result.success && result.agentId) {
      setState({
        status: 'success',
        agentId: result.agentId,
        agentName: result.agentName ?? result.agentId,
      });
      onUploadSuccess();
    } else {
      setState({
        status: 'error',
        message: result.error ?? 'Upload failed. Please try again.',
        details: result.details,
      });
    }
  };

  const reset = () => {
    setState({ status: 'idle' });
    setIsDragging(false);
  };

  const isUploading = state.status === 'uploading';

  return (
    <div className="flex flex-col gap-4">
      {/* ── Drop zone ── */}
      {(state.status === 'idle' || state.status === 'error') && (
        <div
          role="button"
          tabIndex={0}
          aria-label="Drop zone for YAML agent file"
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
          <Upload
            className={`h-10 w-10 ${isDragging ? 'text-[#003087]' : 'text-gray-400'}`}
          />
          <div>
            <p className="text-sm font-medium text-gray-700">
              {isDragging ? 'Release to load file' : 'Drag & drop a YAML agent file'}
            </p>
            <p className="mt-1 text-xs text-gray-500">
              .yaml or .yml · max 1 MB
            </p>
          </div>
          <span className="mt-1 rounded-md border border-gray-200 bg-white px-3 py-1.5 text-xs font-medium text-gray-600 shadow-sm hover:bg-gray-50">
            Browse files
          </span>
          <input
            ref={inputRef}
            type="file"
            accept=".yaml,.yml"
            className="hidden"
            onChange={handleFileInput}
          />
        </div>
      )}

      {/* ── Error alert ── */}
      {state.status === 'error' && (
        <Alert className="border-red-200 bg-red-50">
          <XCircle className="h-4 w-4 text-red-600" />
          <AlertTitle className="text-red-800">Upload failed</AlertTitle>
          <AlertDescription className="text-red-700">
            <p>{state.message}</p>
            {state.details && state.details.length > 0 && (
              <ul className="mt-2 list-inside list-disc space-y-0.5 text-xs">
                {state.details.map((d, i) => (
                  <li key={i}>{d}</li>
                ))}
              </ul>
            )}
          </AlertDescription>
        </Alert>
      )}

      {/* ── Preview card ── */}
      {state.status === 'ready' && (
        <div className="overflow-hidden rounded-xl border border-gray-200 bg-white shadow-sm">
          {/* Card header */}
          <div className="flex items-center justify-between border-b border-gray-100 bg-gray-50 px-4 py-3">
            <div className="flex items-center gap-2">
              <FileCode2 className="h-4 w-4 text-[#003087]" />
              <span className="text-sm font-medium text-gray-800">{state.file.name}</span>
              <span className="rounded-full bg-gray-200 px-2 py-0.5 text-xs text-gray-500">
                {(state.file.size / 1024).toFixed(1)} KB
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

          {/* Syntax-highlighted preview */}
          <div className="max-h-72 overflow-auto text-xs">
            <SyntaxHighlighter
              language="yaml"
              style={githubGist}
              showLineNumbers
              lineNumberStyle={{ color: '#adb5bd', fontSize: '11px', minWidth: '2.5em' }}
              customStyle={{ margin: 0, padding: '12px 16px', background: 'transparent' }}
            >
              {state.content}
            </SyntaxHighlighter>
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
              disabled={isUploading}
              className={[
                'flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium text-white',
                'bg-[#003087] hover:bg-[#002060] transition-colors disabled:opacity-60 disabled:cursor-not-allowed',
              ].join(' ')}
            >
              {isUploading ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Uploading…
                </>
              ) : (
                <>
                  <Upload className="h-4 w-4" />
                  Upload Agent
                </>
              )}
            </button>
          </div>
        </div>
      )}

      {/* Uploading state — keep the preview visible with spinner overlay */}
      {state.status === 'uploading' && (
        <div className="flex items-center justify-center gap-3 rounded-xl border border-gray-200 bg-gray-50 py-10">
          <Loader2 className="h-6 w-6 animate-spin text-[#003087]" />
          <span className="text-sm text-gray-600">Validating and uploading agent…</span>
        </div>
      )}

      {/* ── Success alert ── */}
      {state.status === 'success' && (
        <div className="flex flex-col gap-3">
          <Alert className="border-green-200 bg-green-50">
            <CheckCircle2 className="h-4 w-4 text-green-600" />
            <AlertTitle className="text-green-800">Agent uploaded successfully</AlertTitle>
            <AlertDescription className="text-green-700">
              <span className="font-medium">{state.agentName}</span> is now active and will
              respond to its configured trigger events.
            </AlertDescription>
          </Alert>
          <button
            onClick={reset}
            className="self-start text-sm text-[#003087] hover:underline transition-colors"
          >
            Upload another agent
          </button>
        </div>
      )}
    </div>
  );
}
