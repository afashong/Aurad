import {
  RefreshCw,
  CheckCircle2,
  XCircle,
  AlertCircle,
  Clock,
  RotateCcw,
  ChevronDown,
  ChevronUp,
  Activity,
} from 'lucide-react';
import { Card } from '../ui/card';
import { Badge } from '../ui/badge';
import { Button } from '../ui/button';
import { useState, useEffect, useCallback } from 'react';
import { api } from '../../../services';

// ─── Types ───────────────────────────────────────────────────────────────────

interface ReconciliationWindow {
  hours: number;
  from: string;
  to: string;
}

interface ReconciliationTotals {
  received: number;
  processed: number;
  failed: number;
  retried: number;
  rejected: number;
}

interface DeliveryLogEntry {
  id: string;
  source: string;
  eventType: string;
  status: string;
  auditId: string | null;
  documentId: string | null;
  errorMessage: string | null;
  retryCount: number;
  nextRetryAt: string | null;
  createdAt: string;
  processedAt: string | null;
}

interface ReconciliationData {
  window: ReconciliationWindow;
  totals: ReconciliationTotals;
  pending: number;
  successRate: number | null;
  recentEntries: DeliveryLogEntry[];
}

// ─── Sub-components ──────────────────────────────────────────────────────────

const STATUS_CONFIG: Record<string, { label: string; color: string; icon: typeof CheckCircle2 }> = {
  received:  { label: 'Received',  color: 'bg-blue-100 text-blue-700',   icon: Clock },
  processed: { label: 'Processed', color: 'bg-green-100 text-green-700', icon: CheckCircle2 },
  failed:    { label: 'Failed',    color: 'bg-red-100 text-red-700',     icon: XCircle },
  retried:   { label: 'Retrying',  color: 'bg-amber-100 text-amber-700', icon: RotateCcw },
  rejected:  { label: 'Rejected',  color: 'bg-gray-100 text-gray-600',   icon: AlertCircle },
};

function StatusBadge({ status }: { status: string }) {
  const cfg = STATUS_CONFIG[status] || { label: status, color: 'bg-gray-100 text-gray-600', icon: AlertCircle };
  const Icon = cfg.icon;
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium ${cfg.color}`}>
      <Icon className="w-3 h-3" />
      {cfg.label}
    </span>
  );
}

function StatCard({ label, value, sub, color }: { label: string; value: number | string; sub?: string; color: string }) {
  return (
    <div className={`rounded-xl p-4 ${color}`}>
      <p className="text-xs font-medium opacity-70 mb-1">{label}</p>
      <p className="text-2xl font-bold">{value}</p>
      {sub && <p className="text-xs opacity-60 mt-0.5">{sub}</p>}
    </div>
  );
}

function EntryRow({ entry, onRetry, retrying }: {
  entry: DeliveryLogEntry;
  onRetry: (id: string) => void;
  retrying: boolean;
}) {
  const [expanded, setExpanded] = useState(false);
  const canRetry = entry.status === 'failed' || entry.status === 'rejected';

  return (
    <div className="border border-gray-100 rounded-lg overflow-hidden">
      <div
        className="flex items-center justify-between px-4 py-3 cursor-pointer hover:bg-gray-50/60 transition-colors"
        onClick={() => setExpanded(v => !v)}
      >
        <div className="flex items-center gap-3 min-w-0">
          <StatusBadge status={entry.status} />
          <span className="text-sm font-medium text-gray-800 truncate">{entry.eventType}</span>
          {entry.retryCount > 0 && (
            <span className="text-xs text-gray-400">×{entry.retryCount}</span>
          )}
        </div>
        <div className="flex items-center gap-3 shrink-0">
          <span className="text-xs text-gray-400">
            {new Date(entry.createdAt).toLocaleString()}
          </span>
          {canRetry && (
            <Button
              size="sm"
              variant="outline"
              className="h-6 px-2 text-xs border-amber-300 text-amber-700 hover:bg-amber-50"
              onClick={e => { e.stopPropagation(); onRetry(entry.id); }}
              disabled={retrying}
            >
              {retrying ? <RefreshCw className="w-3 h-3 animate-spin" /> : 'Retry'}
            </Button>
          )}
          {expanded ? <ChevronUp className="w-3.5 h-3.5 text-gray-400" /> : <ChevronDown className="w-3.5 h-3.5 text-gray-400" />}
        </div>
      </div>

      {expanded && (
        <div className="border-t border-gray-100 px-4 py-3 bg-gray-50/40 space-y-1.5 text-xs text-gray-600">
          <div className="grid grid-cols-2 gap-x-6 gap-y-1">
            <span><span className="font-medium">Log ID:</span> <span className="font-mono">{entry.id}</span></span>
            <span><span className="font-medium">Audit ID:</span> {entry.auditId || '—'}</span>
            <span><span className="font-medium">Document ID:</span> {entry.documentId || '—'}</span>
            <span><span className="font-medium">Processed:</span> {entry.processedAt ? new Date(entry.processedAt).toLocaleString() : '—'}</span>
            {entry.nextRetryAt && (
              <span><span className="font-medium">Next retry:</span> {new Date(entry.nextRetryAt).toLocaleString()}</span>
            )}
          </div>
          {entry.errorMessage && (
            <div className="mt-2 rounded bg-red-50 border border-red-100 p-2 font-mono text-red-700 whitespace-pre-wrap break-all">
              {entry.errorMessage}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// ─── Main component ──────────────────────────────────────────────────────────

const WINDOW_OPTIONS = [
  { label: '1 h',  hours: 1 },
  { label: '6 h',  hours: 6 },
  { label: '24 h', hours: 24 },
  { label: '7 d',  hours: 168 },
];

export function AdermReconciliation() {
  const [data, setData] = useState<ReconciliationData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [hours, setHours] = useState(24);
  const [statusFilter, setStatusFilter] = useState<string>('');
  const [retryingId, setRetryingId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({ hours: String(hours) });
      if (statusFilter) params.set('status', statusFilter);
      const res = await api.get<ReconciliationData>(`/integrations/system/aderm/reconciliation?${params}`);
      if (res.data) setData(res.data);
    } catch (e: any) {
      setError(e?.message || 'Failed to load reconciliation data');
    } finally {
      setLoading(false);
    }
  }, [hours, statusFilter]);

  useEffect(() => { load(); }, [load]);

  const handleRetry = async (logId: string) => {
    setRetryingId(logId);
    try {
      await api.post(`/integrations/system/aderm/reconciliation/${logId}/retry`, {});
      await load();
    } catch (e: any) {
      setError(e?.message || 'Retry request failed');
    } finally {
      setRetryingId(null);
    }
  };

  const successPct = data?.successRate != null
    ? `${(data.successRate * 100).toFixed(1)}%`
    : '—';

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Activity className="w-5 h-5 text-[#003087]" />
          <h2 className="text-xl font-bold text-[#003087]">ADERM Webhook Reconciliation</h2>
        </div>
        <div className="flex items-center gap-2">
          {/* Window picker */}
          <div className="flex rounded-lg border border-gray-200 overflow-hidden">
            {WINDOW_OPTIONS.map(opt => (
              <button
                key={opt.hours}
                onClick={() => setHours(opt.hours)}
                className={`px-3 py-1 text-xs font-medium transition-colors ${
                  hours === opt.hours
                    ? 'bg-[#003087] text-white'
                    : 'text-gray-600 hover:bg-gray-50'
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
          <Button
            size="sm"
            variant="outline"
            onClick={load}
            disabled={loading}
            className="gap-1.5"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </Button>
        </div>
      </div>

      {error && (
        <div className="flex items-center gap-2 p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm">
          <AlertCircle className="w-4 h-4 shrink-0" />
          {error}
        </div>
      )}

      {/* Stat cards */}
      {data && (
        <>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
            <StatCard label="Received"    value={data.totals.received}  color="bg-blue-50 text-blue-800" />
            <StatCard label="Processed"   value={data.totals.processed} color="bg-green-50 text-green-800" />
            <StatCard label="Failed"      value={data.totals.failed}    color="bg-red-50 text-red-800" />
            <StatCard label="Retrying"    value={data.totals.retried}   color="bg-amber-50 text-amber-800" />
            <StatCard label="Rejected"    value={data.totals.rejected}  color="bg-gray-100 text-gray-700" />
            <StatCard
              label="Success rate"
              value={successPct}
              sub={`${data.pending} pending`}
              color={data.successRate != null && data.successRate < 0.9
                ? 'bg-red-50 text-red-800'
                : 'bg-emerald-50 text-emerald-800'}
            />
          </div>

          {/* Window info */}
          <p className="text-xs text-gray-400">
            Window: {new Date(data.window.from).toLocaleString()} → {new Date(data.window.to).toLocaleString()}
          </p>

          {/* Status filter */}
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-xs text-gray-500 font-medium">Filter:</span>
            {['', 'received', 'processed', 'failed', 'retried', 'rejected'].map(s => (
              <button
                key={s}
                onClick={() => setStatusFilter(s)}
                className={`px-2.5 py-1 rounded-full text-xs font-medium transition-colors ${
                  statusFilter === s
                    ? 'bg-[#003087] text-white'
                    : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
                }`}
              >
                {s || 'All'}
              </button>
            ))}
          </div>

          {/* Delivery log entries */}
          <Card className="p-4 bg-white/70 backdrop-blur-xl border border-white/30 shadow-sm">
            <h3 className="text-sm font-semibold text-gray-700 mb-3">
              Recent Deliveries
              <span className="ml-2 text-xs font-normal text-gray-400">(last 20)</span>
            </h3>
            {data.recentEntries.length === 0 ? (
              <div className="text-center py-8 text-gray-400 text-sm">
                No deliveries in this window
              </div>
            ) : (
              <div className="space-y-2">
                {data.recentEntries.map(entry => (
                  <EntryRow
                    key={entry.id}
                    entry={entry}
                    onRetry={handleRetry}
                    retrying={retryingId === entry.id}
                  />
                ))}
              </div>
            )}
          </Card>
        </>
      )}

      {loading && !data && (
        <div className="flex items-center justify-center py-16 text-gray-400">
          <RefreshCw className="w-5 h-5 animate-spin mr-2" />
          Loading...
        </div>
      )}
    </div>
  );
}
