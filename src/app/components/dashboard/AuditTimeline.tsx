/**
 * AuditTimeline — Gantt-style timeline for all audits in scope.
 * Shows each audit as a horizontal bar spanning start → target completion.
 * Colour-coded by status. Today line overlaid.
 */
import { useState, useEffect } from 'react';
import { RefreshCw, XCircle, CalendarDays, AlertCircle } from 'lucide-react';
import { Card } from '../ui/card';
import { Badge } from '../ui/badge';
import { Button } from '../ui/button';
import { api } from '../../../services/api';

interface AuditRow {
  id: string;
  auditCode: string;
  name: string;
  auditType: string;
  status: string;
  department: string;
  startDate: string | null;
  targetCompletionDate: string | null;
  actualCompletionDate: string | null;
  progress: number;
  riskLevel: string;
}

// ── Colour maps ───────────────────────────────────────────────────────────────

const STATUS_COLOR: Record<string, { bar: string; badge: string; text: string }> = {
  planning:  { bar: '#003087', badge: 'bg-[#003087]',  text: 'Planning'  },
  fieldwork: { bar: '#D4AF37', badge: 'bg-[#D4AF37]',  text: 'Fieldwork' },
  reporting: { bar: '#8B5CF6', badge: 'bg-purple-500',  text: 'Reporting' },
  completed: { bar: '#00A651', badge: 'bg-[#00A651]',  text: 'Completed' },
};

const RISK_DOT: Record<string, string> = {
  critical: 'bg-[#E31E24]',
  high:     'bg-orange-500',
  medium:   'bg-amber-400',
  low:      'bg-[#00A651]',
};

// ── Helpers ───────────────────────────────────────────────────────────────────

function addDays(date: Date, n: number) {
  const d = new Date(date);
  d.setDate(d.getDate() + n);
  return d;
}

function fmtMonth(date: Date) {
  return date.toLocaleDateString('en-GB', { month: 'short', year: '2-digit' });
}

function fmtDay(date: Date) {
  return date.toLocaleDateString('en-GB', { day: '2-digit', month: 'short' });
}

// ── Component ─────────────────────────────────────────────────────────────────

export function AuditTimeline() {
  const [audits, setAudits] = useState<AuditRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>('all');

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.get<{ audits: AuditRow[] }>('/audits?limit=100');
      if (res.data?.audits) setAudits(res.data.audits);
      else setError(res.error || 'Failed to load audits');
    } catch {
      setError('Failed to load audit timeline');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  // ── Filter ──────────────────────────────────────────────────────────────────
  const filtered = statusFilter === 'all'
    ? audits
    : audits.filter(a => a.status === statusFilter);

  // ── Date range for the chart ─────────────────────────────────────────────
  const today = new Date();
  today.setHours(0, 0, 0, 0);

  const dates = filtered.flatMap(a => [
    a.startDate ? new Date(a.startDate) : null,
    a.targetCompletionDate ? new Date(a.targetCompletionDate) : null,
    a.actualCompletionDate ? new Date(a.actualCompletionDate) : null,
  ]).filter(Boolean) as Date[];

  const minDate = dates.length ? new Date(Math.min(...dates.map(d => d.getTime()))) : addDays(today, -30);
  const maxDate = dates.length ? new Date(Math.max(...dates.map(d => d.getTime()))) : addDays(today, 60);

  // Pad 5% on each side
  const totalMs = maxDate.getTime() - minDate.getTime();
  const padMs = Math.max(totalMs * 0.04, 7 * 86400000);
  const chartStart = new Date(minDate.getTime() - padMs);
  const chartEnd   = new Date(maxDate.getTime() + padMs);
  const chartSpan  = chartEnd.getTime() - chartStart.getTime();

  function pct(date: Date) {
    return Math.min(100, Math.max(0, ((date.getTime() - chartStart.getTime()) / chartSpan) * 100));
  }

  // Month tick marks
  const ticks: Date[] = [];
  const tick = new Date(chartStart);
  tick.setDate(1);
  while (tick <= chartEnd) {
    ticks.push(new Date(tick));
    tick.setMonth(tick.getMonth() + 1);
  }

  const todayPct = pct(today);

  // ── Loading / error ─────────────────────────────────────────────────────────
  if (loading) {
    return (
      <div className="space-y-4">
        <div className="h-10 bg-white/70 rounded-xl animate-pulse" />
        {[1,2,3,4,5].map(i => (
          <div key={i} className="h-14 bg-white/70 rounded-xl animate-pulse" />
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <Card className="p-8 text-center">
        <XCircle className="w-10 h-10 text-[#E31E24] mx-auto mb-3" />
        <p className="text-muted-foreground mb-4">{error}</p>
        <Button onClick={load} variant="outline" size="sm">Retry</Button>
      </Card>
    );
  }

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-[#003087]">Audit Timeline</h2>
          <p className="text-sm text-muted-foreground mt-0.5">
            Gantt view · {filtered.length} audit{filtered.length !== 1 ? 's' : ''}
          </p>
        </div>
        <div className="flex items-center gap-2">
          {/* Status filter pills */}
          {(['all', 'planning', 'fieldwork', 'reporting', 'completed'] as const).map(s => (
            <button
              key={s}
              onClick={() => setStatusFilter(s)}
              className={`px-3 py-1 rounded-full text-xs font-medium transition-all capitalize ${
                statusFilter === s
                  ? 'bg-[#003087] text-white shadow'
                  : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
              }`}
            >
              {s}
            </button>
          ))}
          <Button onClick={load} variant="outline" size="sm" className="ml-1">
            <RefreshCw className="w-3.5 h-3.5" />
          </Button>
        </div>
      </div>

      {filtered.length === 0 ? (
        <Card className="p-12 text-center">
          <CalendarDays className="w-10 h-10 text-gray-300 mx-auto mb-3" />
          <p className="text-muted-foreground">No audits match the selected filter</p>
        </Card>
      ) : (
        <Card className="p-5 bg-white/80 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)] overflow-x-auto">
          {/* Month tick header */}
          <div className="flex mb-1 relative" style={{ minWidth: 600 }}>
            {/* Label gutter */}
            <div className="w-52 flex-shrink-0" />
            <div className="flex-1 relative h-5">
              {ticks.map((t, i) => (
                <span
                  key={i}
                  className="absolute text-[10px] text-gray-400 whitespace-nowrap"
                  style={{ left: `${pct(t)}%`, transform: 'translateX(-50%)' }}
                >
                  {fmtMonth(t)}
                </span>
              ))}
            </div>
          </div>

          {/* Rows */}
          <div className="space-y-2" style={{ minWidth: 600 }}>
            {filtered.map(audit => {
              const start = audit.startDate ? new Date(audit.startDate) : null;
              const end   = audit.actualCompletionDate
                ? new Date(audit.actualCompletionDate)
                : audit.targetCompletionDate
                  ? new Date(audit.targetCompletionDate)
                  : null;

              const sc = STATUS_COLOR[audit.status] ?? STATUS_COLOR.planning;
              const hasBar = start && end;
              const left  = hasBar ? pct(start) : 0;
              const width = hasBar ? Math.max(pct(end) - pct(start), 0.8) : 0;
              const isOverdue = end && end < today && audit.status !== 'completed';

              return (
                <div key={audit.id} className="flex items-center gap-3 group">
                  {/* Label */}
                  <div className="w-52 flex-shrink-0 pr-2">
                    <div className="flex items-center gap-1.5">
                      {audit.riskLevel && (
                        <span className={`w-2 h-2 rounded-full flex-shrink-0 ${RISK_DOT[audit.riskLevel] ?? 'bg-gray-300'}`} />
                      )}
                      <p className="text-xs font-semibold text-foreground truncate">{audit.name}</p>
                    </div>
                    <p className="text-[10px] text-muted-foreground truncate ml-3.5">{audit.auditCode}</p>
                  </div>

                  {/* Bar track */}
                  <div className="flex-1 relative h-8 bg-gray-50 rounded-lg overflow-hidden border border-gray-100">
                    {/* Today line */}
                    {todayPct > 0 && todayPct < 100 && (
                      <div
                        className="absolute top-0 bottom-0 w-px bg-[#E31E24] z-10 opacity-60"
                        style={{ left: `${todayPct}%` }}
                      />
                    )}

                    {/* Audit bar */}
                    {hasBar && (
                      <div
                        className="absolute top-1 bottom-1 rounded-md flex items-center px-2 overflow-hidden"
                        style={{
                          left: `${left}%`,
                          width: `${width}%`,
                          backgroundColor: isOverdue ? '#E31E24' : sc.bar,
                          opacity: 0.85,
                        }}
                        title={`${audit.name}: ${fmtDay(start!)} → ${fmtDay(end!)}`}
                      >
                        {/* Progress overlay */}
                        {audit.progress > 0 && audit.status !== 'completed' && (
                          <div
                            className="absolute left-0 top-0 bottom-0 rounded-md"
                            style={{ width: `${audit.progress}%`, backgroundColor: 'rgba(255,255,255,0.25)' }}
                          />
                        )}
                        <span className="text-[9px] font-semibold text-white truncate relative z-10">
                          {audit.status === 'completed'
                            ? '✓ Done'
                            : isOverdue
                              ? '⚠ Overdue'
                              : `${audit.progress}%`
                          }
                        </span>
                      </div>
                    )}

                    {/* No dates warning */}
                    {!hasBar && (
                      <div className="absolute inset-0 flex items-center px-3">
                        <AlertCircle className="w-3 h-3 text-gray-300 mr-1" />
                        <span className="text-[10px] text-gray-300">No dates set</span>
                      </div>
                    )}
                  </div>

                  {/* Status badge */}
                  <Badge className={`${sc.badge} text-white text-[10px] px-2 py-0.5 flex-shrink-0 w-20 justify-center`}>
                    {sc.text}
                  </Badge>
                </div>
              );
            })}
          </div>

          {/* Legend */}
          <div className="flex items-center gap-4 mt-5 pt-4 border-t border-gray-100 text-[10px] text-muted-foreground">
            <div className="flex items-center gap-1.5">
              <div className="w-3 h-3 rounded bg-[#E31E24] opacity-60" />
              <span>Overdue</span>
            </div>
            {Object.entries(STATUS_COLOR).map(([k, v]) => (
              <div key={k} className="flex items-center gap-1.5">
                <div className="w-3 h-3 rounded opacity-70" style={{ backgroundColor: v.bar }} />
                <span>{v.text}</span>
              </div>
            ))}
            <div className="flex items-center gap-1.5 ml-auto">
              <div className="w-px h-3 bg-[#E31E24] opacity-60" />
              <span>Today ({fmtDay(today)})</span>
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}
