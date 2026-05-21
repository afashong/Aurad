import React, { useCallback, useEffect, useMemo, useState } from 'react';
import type { DateRange } from 'react-day-picker';
import { endOfDay, format, isAfter, isBefore, startOfDay } from 'date-fns';
import {
  ArrowUpDown,
  CalendarDays,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Download,
  XCircle,
} from 'lucide-react';
import { Calendar } from './ui/calendar';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from './ui/dialog';
import { Popover, PopoverContent, PopoverTrigger } from './ui/popover';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from './ui/select';
import { Skeleton } from './ui/skeleton';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from './ui/table';
import { studioService, type AgentExecutionLog } from '../../services/studio.service';

// ---------------------------------------------------------------------------
// Constants & types
// ---------------------------------------------------------------------------

const PAGE_SIZE = 20;

interface Props {
  agentId: string;
  onClose: () => void;
}

interface Filters {
  status: 'all' | 'success' | 'failed';
  dateRange: DateRange | undefined;
  minConfidence: '' | '40' | '60' | '80';
}

const DEFAULT_FILTERS: Filters = { status: 'all', dateRange: undefined, minConfidence: '' };

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function extractConfidence(log: AgentExecutionLog): number | null {
  if (!log.outputData) return null;
  const score =
    (log.outputData as Record<string, unknown>).confidence_score ??
    (log.outputData as Record<string, unknown>).confidenceScore;
  return typeof score === 'number' ? score : null;
}

function normalisePct(score: number): number {
  // Agents may return 0–1 or 0–100; normalise to 0–100
  return score > 1 ? score : score * 100;
}

function truncateJson(obj: Record<string, unknown> | null, maxLen = 80): string {
  if (!obj) return '—';
  const str = JSON.stringify(obj);
  return str.length > maxLen ? `${str.slice(0, maxLen)}…` : str;
}

function exportToCsv(agentId: string, rows: AgentExecutionLog[]): void {
  const headers = [
    'Timestamp',
    'Trigger Type',
    'Trigger Value',
    'Success',
    'Confidence',
    'Execution Time (ms)',
    'Error',
  ];
  const data = rows.map(log => {
    const conf = extractConfidence(log);
    return [
      log.createdAt,
      log.triggerType ?? '',
      log.triggerValue ?? '',
      log.success ? 'Success' : 'Failed',
      conf !== null ? `${normalisePct(conf).toFixed(0)}%` : '',
      String(log.executionTimeMs),
      log.errorMessage ?? '',
    ];
  });
  const csv = [headers, ...data]
    .map(row => row.map(cell => `"${String(cell).replace(/"/g, '""')}"`).join(','))
    .join('\n');
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = `agent-${agentId}-logs-${format(new Date(), 'yyyy-MM-dd')}.csv`;
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);
  URL.revokeObjectURL(url);
}

// ---------------------------------------------------------------------------
// Sub-components
// ---------------------------------------------------------------------------

function ConfidenceBadge({ score }: { score: number | null }) {
  if (score === null) {
    return <span className="text-gray-400 text-xs">—</span>;
  }
  const pct = normalisePct(score);
  const label = `${pct.toFixed(0)}%`;
  if (pct >= 80) {
    return (
      <span className="inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium bg-green-50 text-green-700 ring-1 ring-inset ring-green-600/20">
        {label}
      </span>
    );
  }
  if (pct >= 60) {
    return (
      <span className="inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium bg-yellow-50 text-yellow-700 ring-1 ring-inset ring-yellow-600/20">
        {label}
      </span>
    );
  }
  return (
    <span className="inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium bg-red-50 text-red-700 ring-1 ring-inset ring-red-600/20">
      {label}
    </span>
  );
}

function FormattedJson({ obj }: { obj: Record<string, unknown> | null }) {
  if (!obj) {
    return <p className="text-gray-400 text-xs italic">No data</p>;
  }
  return (
    <pre className="text-xs bg-gray-100 rounded-md p-3 overflow-auto max-h-44 text-gray-700 whitespace-pre-wrap break-all font-mono leading-relaxed">
      {JSON.stringify(obj, null, 2)}
    </pre>
  );
}

function SkeletonRows() {
  return (
    <>
      {Array.from({ length: 6 }).map((_, i) => (
        <TableRow key={i}>
          <TableCell><Skeleton className="h-4 w-32" /></TableCell>
          <TableCell><Skeleton className="h-4 w-24" /></TableCell>
          <TableCell><Skeleton className="h-4 w-44" /></TableCell>
          <TableCell><Skeleton className="h-4 w-44" /></TableCell>
          <TableCell><Skeleton className="h-5 w-12 rounded-full mx-auto" /></TableCell>
          <TableCell><Skeleton className="h-4 w-16" /></TableCell>
          <TableCell><Skeleton className="h-4 w-4 rounded-full mx-auto" /></TableCell>
        </TableRow>
      ))}
    </>
  );
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export function AgentLogsViewer({ agentId, onClose }: Props) {
  const [logs, setLogs] = useState<AgentExecutionLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [fetchError, setFetchError] = useState<string | null>(null);
  const [filters, setFilters] = useState<Filters>(DEFAULT_FILTERS);
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc');
  const [page, setPage] = useState(1);
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [datePickerOpen, setDatePickerOpen] = useState(false);

  // Fetch on mount
  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setFetchError(null);
    studioService
      .getAgentLogs(agentId)
      .then(data => {
        if (!cancelled) {
          setLogs(data);
          setLoading(false);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setFetchError(
            err instanceof Error ? err.message : 'Failed to load logs.',
          );
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [agentId]);

  const setFilter = useCallback(
    <K extends keyof Filters>(key: K, value: Filters[K]) => {
      setFilters(prev => ({ ...prev, [key]: value }));
      setPage(1);
    },
    [],
  );

  // Filtered + sorted + paginated (all derived, no duplicate state)
  const filtered = useMemo(() => {
    return logs.filter(log => {
      if (filters.status === 'success' && !log.success) return false;
      if (filters.status === 'failed' && log.success) return false;
      if (filters.dateRange?.from) {
        if (isBefore(new Date(log.createdAt), startOfDay(filters.dateRange.from))) return false;
      }
      if (filters.dateRange?.to) {
        if (isAfter(new Date(log.createdAt), endOfDay(filters.dateRange.to))) return false;
      }
      if (filters.minConfidence) {
        const conf = extractConfidence(log);
        const threshold = parseInt(filters.minConfidence, 10);
        if (conf === null || normalisePct(conf) < threshold) return false;
      }
      return true;
    });
  }, [logs, filters]);

  const sorted = useMemo(
    () =>
      [...filtered].sort((a, b) => {
        const diff =
          new Date(a.createdAt).getTime() - new Date(b.createdAt).getTime();
        return sortDir === 'asc' ? diff : -diff;
      }),
    [filtered, sortDir],
  );

  const totalPages = Math.max(1, Math.ceil(sorted.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const paginated = sorted.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  const dateRangeLabel = (() => {
    const { from, to } = filters.dateRange ?? {};
    if (from && to) return `${format(from, 'MMM d')} – ${format(to, 'MMM d, yyyy')}`;
    if (from) return `From ${format(from, 'MMM d, yyyy')}`;
    return 'Date range';
  })();

  return (
    <Dialog open onOpenChange={open => { if (!open) onClose(); }}>
      <DialogContent className="sm:max-w-6xl max-h-[90vh] flex flex-col gap-4 overflow-hidden p-6">
        {/* Header */}
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            Execution Logs
            {!loading && (
              <span className="text-sm font-normal text-gray-500">
                ({filtered.length} of {logs.length})
              </span>
            )}
          </DialogTitle>
        </DialogHeader>

        {/* Filters bar */}
        <div className="flex flex-wrap items-center gap-2">
          <Select
            value={filters.status}
            onValueChange={v => setFilter('status', v as Filters['status'])}
          >
            <SelectTrigger size="sm" className="w-36">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All statuses</SelectItem>
              <SelectItem value="success">Success only</SelectItem>
              <SelectItem value="failed">Failed only</SelectItem>
            </SelectContent>
          </Select>

          <Select
            value={filters.minConfidence || 'any'}
            onValueChange={v =>
              setFilter('minConfidence', v === 'any' ? '' : (v as Filters['minConfidence']))
            }
          >
            <SelectTrigger size="sm" className="w-40">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="any">Any confidence</SelectItem>
              <SelectItem value="40">≥ 40%</SelectItem>
              <SelectItem value="60">≥ 60%</SelectItem>
              <SelectItem value="80">≥ 80%</SelectItem>
            </SelectContent>
          </Select>

          {/* Date range picker (Popover + Calendar with mode="range") */}
          <Popover open={datePickerOpen} onOpenChange={setDatePickerOpen}>
            <PopoverTrigger asChild>
              <button
                className={[
                  'flex h-8 items-center gap-2 rounded-md border px-3 text-sm transition-colors',
                  filters.dateRange?.from
                    ? 'border-[#003087] bg-[#003087]/5 text-[#003087]'
                    : 'border-input bg-input-background text-foreground hover:bg-accent',
                ].join(' ')}
              >
                <CalendarDays className="h-3.5 w-3.5 shrink-0" />
                {dateRangeLabel}
              </button>
            </PopoverTrigger>
            <PopoverContent className="w-auto p-0" align="start">
              <Calendar
                mode="range"
                selected={filters.dateRange}
                onSelect={range => {
                  setFilter('dateRange', range);
                  if (range?.from && range?.to) setDatePickerOpen(false);
                }}
                initialFocus
              />
              {filters.dateRange?.from && (
                <div className="border-t px-3 py-2">
                  <button
                    className="w-full rounded py-1 text-xs text-gray-500 hover:text-gray-800 transition-colors"
                    onClick={() => {
                      setFilter('dateRange', undefined);
                      setDatePickerOpen(false);
                    }}
                  >
                    Clear dates
                  </button>
                </div>
              )}
            </PopoverContent>
          </Popover>

          <div className="flex-1" />

          <button
            onClick={() => exportToCsv(agentId, sorted)}
            disabled={sorted.length === 0}
            className="flex h-8 items-center gap-1.5 rounded-md border border-gray-200 bg-white px-3 text-xs font-medium text-gray-600 shadow-sm hover:bg-gray-50 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            <Download className="h-3.5 w-3.5" />
            Export CSV
          </button>
        </div>

        {/* Fetch error */}
        {fetchError && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {fetchError}
          </div>
        )}

        {/* Table */}
        <div className="flex-1 min-h-0 overflow-auto rounded-lg border border-gray-200">
          <Table>
            <TableHeader>
              <TableRow className="bg-gray-50 hover:bg-gray-50">
                <TableHead className="w-44">
                  <button
                    className="flex items-center gap-1 font-medium hover:text-[#003087] transition-colors"
                    onClick={() => setSortDir(d => (d === 'asc' ? 'desc' : 'asc'))}
                  >
                    Timestamp
                    <ArrowUpDown className="h-3 w-3 opacity-60" />
                  </button>
                </TableHead>
                <TableHead className="w-36">Trigger Event</TableHead>
                <TableHead>Input Preview</TableHead>
                <TableHead>Analysis Preview</TableHead>
                <TableHead className="w-24 text-center">Confidence</TableHead>
                <TableHead className="w-28">Exec Time</TableHead>
                <TableHead className="w-14 text-center">Status</TableHead>
              </TableRow>
            </TableHeader>

            <TableBody>
              {loading ? (
                <SkeletonRows />
              ) : paginated.length === 0 ? (
                <TableRow>
                  <TableCell
                    colSpan={7}
                    className="py-14 text-center text-sm text-gray-400"
                  >
                    {logs.length === 0
                      ? 'No execution logs for this agent yet.'
                      : 'No logs match the current filters.'}
                  </TableCell>
                </TableRow>
              ) : (
                paginated.map(log => {
                  const conf = extractConfidence(log);
                  const isExpanded = expandedId === log.id;

                  return (
                    <React.Fragment key={log.id}>
                      {/* Main row */}
                      <TableRow
                        onClick={() => setExpandedId(isExpanded ? null : log.id)}
                        className="cursor-pointer"
                        data-state={isExpanded ? 'selected' : undefined}
                      >
                        <TableCell className="text-xs text-gray-600">
                          <div className="flex items-center gap-1.5">
                            {isExpanded
                              ? <ChevronDown className="h-3 w-3 shrink-0 text-gray-400" />
                              : <ChevronRight className="h-3 w-3 shrink-0 text-gray-400" />
                            }
                            <span className="whitespace-nowrap">
                              {format(new Date(log.createdAt), 'MMM d, yyyy HH:mm:ss')}
                            </span>
                          </div>
                        </TableCell>

                        <TableCell className="text-xs">
                          <p className="font-medium text-gray-700 truncate max-w-[120px]">
                            {log.triggerType ?? '—'}
                          </p>
                          {log.triggerValue && (
                            <p className="text-gray-400 truncate max-w-[120px] mt-0.5">
                              {log.triggerValue}
                            </p>
                          )}
                        </TableCell>

                        <TableCell className="text-xs text-gray-500 font-mono max-w-[200px]">
                          <span className="truncate block">{truncateJson(log.inputData)}</span>
                        </TableCell>

                        <TableCell className="text-xs text-gray-500 font-mono max-w-[200px]">
                          <span className="truncate block">{truncateJson(log.outputData)}</span>
                        </TableCell>

                        <TableCell className="text-center">
                          <ConfidenceBadge score={conf} />
                        </TableCell>

                        <TableCell className="text-xs text-gray-600 whitespace-nowrap">
                          {log.executionTimeMs.toLocaleString()} ms
                        </TableCell>

                        <TableCell className="text-center">
                          {log.success ? (
                            <CheckCircle2 className="h-4 w-4 text-green-500 mx-auto" aria-label="Success" />
                          ) : (
                            <XCircle className="h-4 w-4 text-red-500 mx-auto" aria-label="Failed" />
                          )}
                        </TableCell>
                      </TableRow>

                      {/* Expanded detail row */}
                      {isExpanded && (
                        <TableRow className="bg-gray-50 hover:bg-gray-50">
                          <TableCell colSpan={7} className="py-4 px-6">
                            <div className="grid grid-cols-2 gap-4">
                              <div>
                                <p className="text-[10px] font-semibold uppercase tracking-wider text-gray-500 mb-2">
                                  Input Data
                                </p>
                                <FormattedJson obj={log.inputData} />
                              </div>
                              <div>
                                <p className="text-[10px] font-semibold uppercase tracking-wider text-gray-500 mb-2">
                                  Output / Analysis
                                </p>
                                <FormattedJson obj={log.outputData} />
                              </div>
                            </div>
                            {log.errorMessage && (
                              <div className="mt-3 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                                <span className="font-semibold">Error: </span>
                                {log.errorMessage}
                              </div>
                            )}
                          </TableCell>
                        </TableRow>
                      )}
                    </React.Fragment>
                  );
                })
              )}
            </TableBody>
          </Table>
        </div>

        {/* Pagination */}
        {!loading && totalPages > 1 && (
          <div className="flex items-center justify-between pt-1 shrink-0">
            <span className="text-xs text-gray-500">
              Page {safePage} of {totalPages} · {sorted.length.toLocaleString()} result{sorted.length !== 1 ? 's' : ''}
            </span>
            <div className="flex items-center gap-2">
              <button
                disabled={safePage <= 1}
                onClick={() => setPage(p => p - 1)}
                className="rounded-md border px-3 py-1 text-xs text-gray-600 hover:bg-gray-50 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
              >
                Previous
              </button>
              <button
                disabled={safePage >= totalPages}
                onClick={() => setPage(p => p + 1)}
                className="rounded-md border px-3 py-1 text-xs text-gray-600 hover:bg-gray-50 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
              >
                Next
              </button>
            </div>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
