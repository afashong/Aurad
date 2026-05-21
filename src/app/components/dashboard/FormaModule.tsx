/**
 * FormaModule — ECAP Forma
 *
 * Four-step wizard:
 *   1. Upload   — drag-drop or click to upload Excel/CSV
 *   2. Map      — AI proposes column mappings, human reviews each
 *   3. Generate — one click to produce ECAP Excel
 *   4. Distribute — download and/or email to recipients
 */
import { useState, useEffect, useRef, useCallback } from 'react';
import {
  Upload, Sparkles, CheckCircle2, Download, Mail,
  AlertTriangle, Loader2, X, ChevronRight, RefreshCw,
  FileSpreadsheet, Plus, Trash2, ArrowRight, Clock,
} from 'lucide-react';
import { Button } from '../ui/button';
import { Badge } from '../ui/badge';
import { formaService, FormaJob } from '../../../services/forma.service';

const ECAP_COLUMNS_FALLBACK = [
  'Exception ID', 'Exception Description', 'Root Cause', 'Risk Category',
  'Risk Level', 'Department / Business Unit', 'Process Area', 'Control Reference',
  'Control Objective', 'Exception Type', 'Financial Impact', 'Date Identified',
  'Auditor', 'Management Response', 'Action Owner', 'Target Remediation Date', 'Status',
];

type Step = 'upload' | 'map' | 'generate' | 'distribute';

const STEPS: { key: Step; label: string }[] = [
  { key: 'upload',     label: '1. Upload' },
  { key: 'map',        label: '2. Map Columns' },
  { key: 'generate',   label: '3. Generate' },
  { key: 'distribute', label: '4. Distribute' },
];

const CONFIDENCE_COLOR = (c: number) =>
  c >= 0.8 ? 'text-[#00A651]' : c >= 0.5 ? 'text-[#D4AF37]' : 'text-[#E31E24]';

interface Props {
  auditId?: string;
}

export function FormaModule({ auditId }: Props) {
  const [step, setStep] = useState<Step>('upload');

  // Step 1 state
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Job state (drives all steps)
  const [job, setJob] = useState<FormaJob | null>(null);
  const [ecapColumns, setEcapColumns] = useState<string[]>(ECAP_COLUMNS_FALLBACK);

  // Step 2 — mapping editor
  const [mapping, setMapping] = useState<Record<string, string | null>>({});
  const [aiPolling, setAiPolling] = useState(false);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // Step 4 — distribution
  const [emailInput, setEmailInput] = useState('');
  const [recipients, setRecipients] = useState<string[]>([]);
  const [emailSubject, setEmailSubject] = useState('');
  const [sending, setSending] = useState(false);
  const [sendResult, setSendResult] = useState<{ ok: boolean; msg: string } | null>(null);

  // Load ECAP columns from backend once
  useEffect(() => {
    formaService.getEcapColumns()
      .then(r => { if (r.data?.columns?.length) setEcapColumns(r.data.columns); })
      .catch(() => {});
  }, []);

  // Initialise mapping from AI proposal when job reaches awaiting_review
  useEffect(() => {
    if (job?.status === 'awaiting_review' && job.aiMapping) {
      setMapping({ ...job.aiMapping });
      setAiPolling(false);
      if (pollRef.current) { clearInterval(pollRef.current); pollRef.current = null; }
    }
    if (job?.status === 'ready' || job?.status === 'emailed') {
      setStep('distribute');
    }
    if (job?.status === 'generating') {
      startPolling(job.id);
    }
  }, [job?.status]);

  const startPolling = useCallback((jobId: string) => {
    if (pollRef.current) return;
    pollRef.current = setInterval(async () => {
      const res = await formaService.getJob(jobId).catch(() => null);
      if (res?.data) setJob(res.data);
      if (res?.data?.status === 'ready' || res?.data?.status === 'failed') {
        clearInterval(pollRef.current!);
        pollRef.current = null;
      }
    }, 3000);
  }, []);

  useEffect(() => () => { if (pollRef.current) clearInterval(pollRef.current); }, []);

  // ── Step 1 helpers ──────────────────────────────────────────────────────

  const handleFile = async (file: File) => {
    setUploadError(null);
    setUploading(true);
    try {
      const res = await formaService.upload(file, auditId);
      if (!res.data?.jobId) throw new Error(res.error || 'Upload failed');
      const jobRes = await formaService.getJob(res.data.jobId);
      if (jobRes.data) setJob(jobRes.data);
      // pre-fill mapping with nulls
      const initial: Record<string, string | null> = {};
      (res.data.sourceColumns || []).forEach(c => { initial[c] = null; });
      setMapping(initial);
      setStep('map');
    } catch (e: any) {
      setUploadError(e.message || 'Upload failed');
    } finally {
      setUploading(false);
    }
  };

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer.files[0];
    if (file) handleFile(file);
  };

  // ── Step 2 helpers ──────────────────────────────────────────────────────

  const triggerAiMap = async () => {
    if (!job) return;
    setAiPolling(true);
    await formaService.triggerAiMap(job.id).catch(() => {});
    // Poll until awaiting_review
    pollRef.current = setInterval(async () => {
      const res = await formaService.getJob(job.id).catch(() => null);
      if (res?.data) {
        setJob(res.data);
        if (res.data.status === 'awaiting_review' || res.data.status === 'failed') {
          clearInterval(pollRef.current!);
          pollRef.current = null;
          setAiPolling(false);
        }
      }
    }, 2000);
  };

  const handleApprove = async () => {
    if (!job) return;
    const res = await formaService.approveMapping(job.id, mapping).catch(() => null);
    if (res?.data) {
      setStep('generate');
      startPolling(job.id);
      // Refresh job state
      const updated = await formaService.getJob(job.id).catch(() => null);
      if (updated?.data) setJob(updated.data);
    }
  };

  // ── Step 4 helpers ──────────────────────────────────────────────────────

  const addRecipient = () => {
    const email = emailInput.trim();
    if (email && !recipients.includes(email)) {
      setRecipients(r => [...r, email]);
    }
    setEmailInput('');
  };

  const handleSendEmail = async () => {
    if (!job || !recipients.length) return;
    setSending(true);
    setSendResult(null);
    try {
      const res = await formaService.sendEmail(job.id, recipients, emailSubject || undefined);
      if (res.data?.sent) {
        setSendResult({ ok: true, msg: `Sent to ${recipients.length} recipient(s).` });
        const updated = await formaService.getJob(job.id).catch(() => null);
        if (updated?.data) setJob(updated.data);
      } else {
        setSendResult({ ok: false, msg: res.error || 'Email failed' });
      }
    } catch (e: any) {
      setSendResult({ ok: false, msg: e.message || 'Email failed' });
    } finally {
      setSending(false);
    }
  };

  const reset = () => {
    setJob(null);
    setStep('upload');
    setMapping({});
    setRecipients([]);
    setEmailSubject('');
    setSendResult(null);
    setUploadError(null);
    if (pollRef.current) { clearInterval(pollRef.current); pollRef.current = null; }
  };

  // ── Render ──────────────────────────────────────────────────────────────

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-lg font-bold text-[#003087] flex items-center gap-2">
            <FileSpreadsheet className="w-5 h-5" />
            ECAP Forma
          </h2>
          <p className="text-xs text-muted-foreground mt-0.5">
            Map exception data to the ECAP standard template with AI assistance
          </p>
        </div>
        {job && (
          <Button size="sm" variant="outline" onClick={reset} className="h-8 text-xs">
            <X className="w-3 h-3 mr-1" />
            New Job
          </Button>
        )}
      </div>

      {/* Step indicator */}
      <div className="flex items-center gap-1">
        {STEPS.map((s, i) => {
          const isActive = s.key === step;
          const isDone =
            (s.key === 'upload'   && ['map','generate','distribute'].includes(step)) ||
            (s.key === 'map'      && ['generate','distribute'].includes(step)) ||
            (s.key === 'generate' && step === 'distribute');
          return (
            <div key={s.key} className="flex items-center gap-1">
              <div className={`px-3 py-1 rounded-full text-xs font-medium transition-colors ${
                isActive ? 'bg-[#003087] text-white' :
                isDone   ? 'bg-[#00A651]/15 text-[#00A651]' :
                           'bg-gray-100 text-muted-foreground'
              }`}>
                {isDone ? <CheckCircle2 className="w-3 h-3 inline mr-1" /> : null}
                {s.label}
              </div>
              {i < STEPS.length - 1 && <ChevronRight className="w-3 h-3 text-muted-foreground flex-shrink-0" />}
            </div>
          );
        })}
      </div>

      {/* ── Step 1: Upload ── */}
      {step === 'upload' && (
        <div
          onDragOver={e => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          onClick={() => !uploading && fileInputRef.current?.click()}
          className={`border-2 border-dashed rounded-xl p-12 text-center cursor-pointer transition-colors ${
            dragging ? 'border-[#003087] bg-[#003087]/5' : 'border-gray-200 hover:border-[#003087]/50 hover:bg-gray-50/50'
          }`}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".xlsx,.xls,.csv"
            className="hidden"
            onChange={e => { const f = e.target.files?.[0]; if (f) handleFile(f); }}
          />
          {uploading ? (
            <div className="flex flex-col items-center gap-3">
              <Loader2 className="w-10 h-10 text-[#003087] animate-spin" />
              <p className="text-sm text-muted-foreground">Reading file headers…</p>
            </div>
          ) : (
            <div className="flex flex-col items-center gap-3">
              <div className="w-14 h-14 rounded-full bg-[#003087]/8 flex items-center justify-center">
                <Upload className="w-7 h-7 text-[#003087]" />
              </div>
              <div>
                <p className="text-sm font-semibold text-foreground">Drop your exception file here</p>
                <p className="text-xs text-muted-foreground mt-1">or click to browse — .xlsx, .xls, or .csv</p>
              </div>
            </div>
          )}
        </div>
      )}
      {uploadError && (
        <div className="flex items-center gap-2 p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-[#E31E24]">
          <AlertTriangle className="w-4 h-4 flex-shrink-0" />
          {uploadError}
        </div>
      )}

      {/* ── Step 2: Map Columns ── */}
      {step === 'map' && job && (
        <div className="bg-white rounded-xl border border-gray-100 shadow-sm overflow-hidden">
          {/* Toolbar */}
          <div className="flex items-center justify-between px-4 py-3 border-b border-gray-100 bg-gray-50/60">
            <div>
              <p className="text-sm font-semibold text-foreground">{job.sourceFilename}</p>
              <p className="text-xs text-muted-foreground">
                {job.sourceColumns.length} columns · {job.sourceRowCount.toLocaleString()} rows
              </p>
            </div>
            <div className="flex gap-2">
              {job.status === 'uploaded' && !aiPolling && (
                <Button size="sm" onClick={triggerAiMap} className="bg-[#003087] hover:bg-[#003087]/90 h-8 text-xs">
                  <Sparkles className="w-3 h-3 mr-1" />
                  AI Propose
                </Button>
              )}
              {aiPolling && (
                <div className="flex items-center gap-2 text-xs text-muted-foreground px-3">
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  AI is proposing mappings…
                </div>
              )}
              {job.status === 'awaiting_review' && (
                <Button size="sm" onClick={handleApprove} className="bg-[#00A651] hover:bg-[#00A651]/90 h-8 text-xs">
                  <CheckCircle2 className="w-3 h-3 mr-1" />
                  Approve &amp; Generate
                </Button>
              )}
            </div>
          </div>

          {/* Mapping rows */}
          <div className="divide-y divide-gray-50">
            {/* Header */}
            <div className="grid grid-cols-2 gap-4 px-4 py-2 bg-gray-50/40">
              <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wide">Source Column</p>
              <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wide">ECAP Target</p>
            </div>

            {job.sourceColumns.map(srcCol => {
              const conf = job.aiConfidence?.[srcCol];
              const current = mapping[srcCol] ?? null;
              return (
                <div key={srcCol} className="grid grid-cols-2 gap-4 px-4 py-2.5 items-center hover:bg-gray-50/40 transition-colors">
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="text-sm text-foreground truncate">{srcCol}</span>
                    {conf !== undefined && (
                      <span className={`text-xs font-medium flex-shrink-0 ${CONFIDENCE_COLOR(conf)}`}>
                        {Math.round(conf * 100)}%
                      </span>
                    )}
                  </div>
                  <select
                    value={current ?? ''}
                    onChange={e => setMapping(m => ({ ...m, [srcCol]: e.target.value || null }))}
                    className="w-full text-sm border border-gray-200 rounded-lg px-3 py-1.5 bg-white focus:outline-none focus:ring-2 focus:ring-[#003087]/30 focus:border-[#003087]"
                  >
                    <option value="">— skip —</option>
                    {ecapColumns.map(c => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                </div>
              );
            })}
          </div>

          {/* Footer summary */}
          <div className="px-4 py-3 border-t border-gray-100 bg-gray-50/40 flex items-center justify-between">
            <p className="text-xs text-muted-foreground">
              {Object.values(mapping).filter(Boolean).length} of {job.sourceColumns.length} columns mapped
            </p>
            {job.status === 'uploaded' && (
              <Button
                size="sm"
                onClick={handleApprove}
                disabled={Object.values(mapping).every(v => !v)}
                className="bg-[#003087] hover:bg-[#003087]/90 h-8 text-xs"
              >
                <ArrowRight className="w-3 h-3 mr-1" />
                Skip AI, Generate Now
              </Button>
            )}
          </div>
        </div>
      )}

      {/* ── Step 3: Generating ── */}
      {step === 'generate' && job && (
        <div className="bg-white rounded-xl border border-gray-100 shadow-sm p-8 text-center">
          {(job.status === 'approved' || job.status === 'generating') && (
            <div className="flex flex-col items-center gap-4">
              <div className="w-16 h-16 rounded-full bg-[#003087]/8 flex items-center justify-center">
                <Loader2 className="w-8 h-8 text-[#003087] animate-spin" />
              </div>
              <div>
                <p className="text-sm font-semibold text-foreground">Generating ECAP Excel…</p>
                <p className="text-xs text-muted-foreground mt-1">
                  Applying your column mapping and formatting the output file
                </p>
              </div>
            </div>
          )}
          {job.status === 'failed' && (
            <div className="flex flex-col items-center gap-4">
              <AlertTriangle className="w-10 h-10 text-[#E31E24]" />
              <p className="text-sm font-semibold text-[#E31E24]">Generation failed</p>
              <p className="text-xs text-muted-foreground">{job.error || 'Unknown error'}</p>
              <Button size="sm" variant="outline" onClick={() => setStep('map')}>
                Back to Mapping
              </Button>
            </div>
          )}
          {job.status === 'ready' && (
            <div className="flex flex-col items-center gap-4">
              <div className="w-16 h-16 rounded-full bg-[#00A651]/10 flex items-center justify-center">
                <CheckCircle2 className="w-8 h-8 text-[#00A651]" />
              </div>
              <p className="text-sm font-semibold text-[#00A651]">ECAP file ready!</p>
              <Button onClick={() => setStep('distribute')} className="bg-[#003087] hover:bg-[#003087]/90">
                Continue to Distribute
                <ChevronRight className="w-4 h-4 ml-1" />
              </Button>
            </div>
          )}
        </div>
      )}

      {/* ── Step 4: Distribute ── */}
      {step === 'distribute' && job && (
        <div className="space-y-4">
          {/* Download card */}
          <div className="bg-white rounded-xl border border-[#00A651]/30 shadow-sm p-5">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-lg bg-[#00A651]/10 flex items-center justify-center">
                  <FileSpreadsheet className="w-5 h-5 text-[#00A651]" />
                </div>
                <div>
                  <p className="text-sm font-semibold text-foreground">{job.outputFilename || 'ECAP Output'}</p>
                  <p className="text-xs text-muted-foreground">Ready to download</p>
                </div>
              </div>
              <a
                href={formaService.getDownloadUrl(job.id)}
                download
                className="inline-flex items-center gap-1.5 px-4 py-2 bg-[#00A651] hover:bg-[#00A651]/90 text-white text-xs font-medium rounded-lg transition-colors"
              >
                <Download className="w-3.5 h-3.5" />
                Download
              </a>
            </div>
          </div>

          {/* Email card */}
          <div className="bg-white rounded-xl border border-gray-100 shadow-sm p-5 space-y-4">
            <div className="flex items-center gap-2 mb-1">
              <Mail className="w-4 h-4 text-[#003087]" />
              <h3 className="text-sm font-semibold text-[#003087]">Email Distribution</h3>
              {job.emailSentAt && (
                <Badge variant="outline" className="text-xs text-[#00A651] border-[#00A651]/30 ml-auto">
                  <Clock className="w-2.5 h-2.5 mr-1" />
                  Sent {new Date(job.emailSentAt).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}
                </Badge>
              )}
            </div>

            {/* Subject */}
            <div>
              <label className="text-xs text-muted-foreground font-medium block mb-1">Subject (optional)</label>
              <input
                type="text"
                value={emailSubject}
                onChange={e => setEmailSubject(e.target.value)}
                placeholder={`ECAP Exceptions — ${job.sourceFilename}`}
                className="w-full text-sm border border-gray-200 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-[#003087]/30 focus:border-[#003087]"
              />
            </div>

            {/* Recipients */}
            <div>
              <label className="text-xs text-muted-foreground font-medium block mb-1">Recipients</label>
              <div className="flex gap-2">
                <input
                  type="email"
                  value={emailInput}
                  onChange={e => setEmailInput(e.target.value)}
                  onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); addRecipient(); } }}
                  placeholder="name@ecobank.com"
                  className="flex-1 text-sm border border-gray-200 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-[#003087]/30 focus:border-[#003087]"
                />
                <Button size="sm" variant="outline" onClick={addRecipient} className="h-9">
                  <Plus className="w-3.5 h-3.5" />
                </Button>
              </div>
              {recipients.length > 0 && (
                <div className="flex flex-wrap gap-1.5 mt-2">
                  {recipients.map(r => (
                    <div key={r} className="flex items-center gap-1 bg-[#003087]/8 text-[#003087] text-xs px-2.5 py-1 rounded-full">
                      {r}
                      <button onClick={() => setRecipients(rs => rs.filter(x => x !== r))}>
                        <X className="w-3 h-3 hover:text-[#E31E24]" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {sendResult && (
              <div className={`flex items-center gap-2 p-2.5 rounded-lg text-sm ${
                sendResult.ok ? 'bg-[#00A651]/10 text-[#00A651]' : 'bg-red-50 text-[#E31E24]'
              }`}>
                {sendResult.ok
                  ? <CheckCircle2 className="w-4 h-4 flex-shrink-0" />
                  : <AlertTriangle className="w-4 h-4 flex-shrink-0" />}
                {sendResult.msg}
              </div>
            )}

            <Button
              onClick={handleSendEmail}
              disabled={!recipients.length || sending}
              className="bg-[#003087] hover:bg-[#003087]/90 w-full"
            >
              {sending
                ? <><Loader2 className="w-4 h-4 mr-2 animate-spin" />Sending…</>
                : <><Mail className="w-4 h-4 mr-2" />Send to {recipients.length || '…'} Recipient{recipients.length !== 1 ? 's' : ''}</>
              }
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
