/**
 * ARatAuditPlan
 *
 * Fetches the annual audit plan and auditor capacity from ARat (via AURA's
 * cached endpoints) and renders:
 *   1. Gantt chart — each planned audit as a proportional bar across the year
 *   2. Capacity table — per-auditor monthly available vs allocated hours
 */
import { useState, useEffect, useMemo } from 'react';
import {
  Calendar, Users, RefreshCw, AlertTriangle, Loader2,
  ChevronLeft, ChevronRight, ExternalLink, BarChart2,
} from 'lucide-react';
import { Button } from '../ui/button';
import { Badge } from '../ui/badge';
import { integrationService, AuditPlanEntry, CapacityRecord } from '../../../services/integration.service';

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

const RISK_COLORS: Record<string, string> = {
  High:   'bg-[#E31E24]',
  Medium: 'bg-[#D4AF37]',
  Low:    'bg-[#00A651]',
};

const RISK_TEXT: Record<string, string> = {
  High:   'text-[#E31E24]',
  Medium: 'text-[#D4AF37]',
  Low:    'text-[#00A651]',
};

/** Convert "2026-03-01" to [0..1] fraction within the given year */
function dateToFraction(dateStr: string, year: number): number {
  const d = new Date(dateStr);
  if (isNaN(d.getTime())) return 0;
  const start = new Date(year, 0, 1).getTime();
  const end   = new Date(year + 1, 0, 1).getTime();
  return Math.max(0, Math.min(1, (d.getTime() - start) / (end - start)));
}

interface GanttBarProps {
  entry: AuditPlanEntry;
  year: number;
}

function GanttBar({ entry, year }: GanttBarProps) {
  const left  = dateToFraction(entry.startDate, year);
  const right = dateToFraction(entry.endDate,   year);
  const width = Math.max(right - left, 0.015); // min 1.5% so thin bars are still visible
  const color = RISK_COLORS[entry.riskLevel] || 'bg-gray-400';

  return (
    <div
      className={`absolute top-1/2 -translate-y-1/2 h-5 rounded-sm ${color} opacity-80 cursor-default`}
      style={{ left: `${left * 100}%`, width: `${width * 100}%` }}
      title={`${entry.name} (${entry.startDate} → ${entry.endDate})`}
    />
  );
}

interface CapacityBarProps {
  allocated: number;
  available: number;
}

function CapacityBar({ allocated, available }: CapacityBarProps) {
  if (!available) return <span className="text-xs text-muted-foreground">—</span>;
  const pct = Math.min(100, Math.round((allocated / available) * 100));
  const color = pct >= 90 ? 'bg-[#E31E24]' : pct >= 70 ? 'bg-[#D4AF37]' : 'bg-[#00A651]';
  return (
    <div className="flex items-center gap-1">
      <div className="w-10 h-2 bg-gray-200 rounded-full overflow-hidden flex-shrink-0">
        <div className={`h-full ${color} rounded-full`} style={{ width: `${pct}%` }} />
      </div>
      <span className="text-xs text-muted-foreground w-7 text-right">{pct}%</span>
    </div>
  );
}

export function ARatAuditPlan() {
  const currentYear = new Date().getFullYear();
  const [year, setYear] = useState(currentYear);

  const [planLoading, setPlanLoading] = useState(true);
  const [planError, setPlanError] = useState<string | null>(null);
  const [planEntries, setPlanEntries] = useState<AuditPlanEntry[]>([]);
  const [planMeta, setPlanMeta] = useState<{ fetchedAt?: string; cached?: boolean; totalHours?: number }>({});

  const [capLoading, setCapLoading] = useState(true);
  const [capRows, setCapRows] = useState<CapacityRecord[]>([]);

  const [activeTab, setActiveTab] = useState<'gantt' | 'capacity'>('gantt');
  const [filterRisk, setFilterRisk] = useState<string>('all');

  const fetchData = (y: number) => {
    setPlanLoading(true);
    setPlanError(null);
    setCapLoading(true);

    integrationService.getAuditPlan(y)
      .then(res => {
        if (res.data?.success && res.data.plan) {
          setPlanEntries(res.data.plan.audits || []);
          setPlanMeta({
            fetchedAt: res.data.plan.fetchedAt ?? undefined,
            cached: res.data.cached,
            totalHours: res.data.plan.totalEstimatedHours,
          });
        } else {
          setPlanError(res.data?.error || 'Failed to load audit plan');
        }
      })
      .catch(() => setPlanError('ARat unavailable'))
      .finally(() => setPlanLoading(false));

    integrationService.getCapacity(y)
      .then(res => { if (res.data?.capacity) setCapRows(res.data.capacity); })
      .catch(() => {})
      .finally(() => setCapLoading(false));
  };

  useEffect(() => { fetchData(year); }, [year]);

  const filteredEntries = useMemo(() =>
    filterRisk === 'all'
      ? planEntries
      : planEntries.filter(e => e.riskLevel === filterRisk),
    [planEntries, filterRisk]
  );

  // Build capacity grid: { [userId]: { [month]: { allocated, available } } }
  const capacityByUser = useMemo(() => {
    const map: Record<string, Record<number, { allocated: number; available: number }>> = {};
    for (const r of capRows) {
      if (!map[r.userId]) map[r.userId] = {};
      map[r.userId][r.month] = { allocated: r.allocatedHours, available: r.availableHours };
    }
    return map;
  }, [capRows]);

  const uniqueUsers = useMemo(() => Object.keys(capacityByUser), [capacityByUser]);

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-lg font-bold text-[#003087] flex items-center gap-2">
            <Calendar className="w-5 h-5" />
            ARat Audit Plan
          </h2>
          <p className="text-xs text-muted-foreground mt-0.5">
            Annual plan from ARat — live-synced
            {planMeta.cached && (
              <span className="ml-2 text-amber-600">(cached — ARat offline)</span>
            )}
          </p>
        </div>
        <div className="flex items-center gap-2">
          {/* Year picker */}
          <div className="flex items-center gap-1 bg-gray-100 rounded-lg px-2 py-1">
            <button
              onClick={() => setYear(y => y - 1)}
              className="p-0.5 hover:text-[#003087] transition-colors"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <span className="text-sm font-semibold text-[#003087] w-10 text-center">{year}</span>
            <button
              onClick={() => setYear(y => y + 1)}
              className="p-0.5 hover:text-[#003087] transition-colors"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
          <Button
            size="sm"
            variant="outline"
            onClick={() => fetchData(year)}
            className="h-8 text-xs"
          >
            <RefreshCw className="w-3 h-3 mr-1" />
            Refresh
          </Button>
          <Button
            size="sm"
            onClick={() => integrationService.openExternalApp('arat').catch(() => {})}
            className="bg-[#003087] hover:bg-[#003087]/90 h-8 text-xs"
          >
            <ExternalLink className="w-3 h-3 mr-1" />
            Open ARat
          </Button>
        </div>
      </div>

      {/* Summary pills */}
      {!planLoading && !planError && (
        <div className="flex flex-wrap gap-2">
          <Badge variant="outline" className="text-xs">
            {planEntries.length} audits planned
          </Badge>
          {planMeta.totalHours !== undefined && planMeta.totalHours > 0 && (
            <Badge variant="outline" className="text-xs">
              {planMeta.totalHours.toLocaleString()} est. hours
            </Badge>
          )}
          {(['High', 'Medium', 'Low'] as const).map(r => {
            const n = planEntries.filter(e => e.riskLevel === r).length;
            if (!n) return null;
            return (
              <Badge key={r} variant="outline" className={`text-xs ${RISK_TEXT[r]} border-current`}>
                {n} {r}
              </Badge>
            );
          })}
          {planMeta.fetchedAt && (
            <span className="text-xs text-muted-foreground self-center">
              Updated {new Date(planMeta.fetchedAt).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}
            </span>
          )}
        </div>
      )}

      {/* Tabs */}
      <div className="flex gap-1 bg-gray-100 rounded-lg p-1 w-fit">
        {([
          { key: 'gantt',    label: 'Gantt View',    Icon: Calendar },
          { key: 'capacity', label: 'Capacity',      Icon: Users },
        ] as const).map(({ key, label, Icon }) => (
          <button
            key={key}
            onClick={() => setActiveTab(key)}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
              activeTab === key
                ? 'bg-white text-[#003087] shadow-sm'
                : 'text-muted-foreground hover:text-foreground'
            }`}
          >
            <Icon className="w-3.5 h-3.5" />
            {label}
          </button>
        ))}
      </div>

      {/* ── Gantt Tab ── */}
      {activeTab === 'gantt' && (
        <div className="bg-white rounded-xl border border-gray-100 shadow-sm overflow-hidden">
          {/* Risk filter */}
          <div className="flex items-center gap-2 px-4 py-2.5 border-b border-gray-100 bg-gray-50/50">
            <span className="text-xs text-muted-foreground">Filter:</span>
            {(['all', 'High', 'Medium', 'Low'] as const).map(r => (
              <button
                key={r}
                onClick={() => setFilterRisk(r)}
                className={`text-xs px-2.5 py-1 rounded-full transition-colors ${
                  filterRisk === r
                    ? 'bg-[#003087] text-white'
                    : 'bg-gray-100 text-muted-foreground hover:bg-gray-200'
                }`}
              >
                {r === 'all' ? 'All' : r}
              </button>
            ))}
          </div>

          {planLoading ? (
            <div className="flex items-center justify-center py-12 gap-2 text-muted-foreground text-sm">
              <Loader2 className="w-4 h-4 animate-spin" />
              Loading audit plan...
            </div>
          ) : planError ? (
            <div className="flex flex-col items-center justify-center py-12 gap-2 text-center">
              <AlertTriangle className="w-8 h-8 text-[#E31E24]" />
              <p className="text-sm font-medium text-[#E31E24]">{planError}</p>
              <p className="text-xs text-muted-foreground">
                No audit plan has been synced from ARat for {year}. Click Refresh or Open ARat to check.
              </p>
            </div>
          ) : filteredEntries.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-12 gap-2 text-center">
              <BarChart2 className="w-8 h-8 text-muted-foreground" />
              <p className="text-sm text-muted-foreground">No audits match this filter.</p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              {/* Month header */}
              <div className="min-w-[700px]">
                <div className="flex border-b border-gray-100">
                  <div className="w-56 flex-shrink-0 px-4 py-2 text-xs font-semibold text-muted-foreground bg-gray-50">
                    Audit
                  </div>
                  <div className="flex-1 grid grid-cols-12">
                    {MONTHS.map(m => (
                      <div key={m} className="px-1 py-2 text-center text-xs text-muted-foreground bg-gray-50 border-l border-gray-100">
                        {m}
                      </div>
                    ))}
                  </div>
                </div>

                {filteredEntries.map((entry, i) => (
                  <div
                    key={`${entry.auditCode}-${i}`}
                    className="flex items-center border-b border-gray-50 hover:bg-gray-50/60 transition-colors"
                    style={{ minHeight: 40 }}
                  >
                    {/* Audit info */}
                    <div className="w-56 flex-shrink-0 px-4 py-2">
                      <p className="text-xs font-medium text-foreground truncate">{entry.name}</p>
                      <div className="flex items-center gap-1.5 mt-0.5">
                        <span className="text-xs text-muted-foreground">{entry.auditCode}</span>
                        <span className={`text-xs font-medium ${RISK_TEXT[entry.riskLevel] || 'text-muted-foreground'}`}>
                          {entry.riskLevel}
                        </span>
                      </div>
                    </div>

                    {/* Gantt bar track */}
                    <div className="flex-1 relative h-10">
                      {/* Month grid lines */}
                      <div className="absolute inset-0 grid grid-cols-12 pointer-events-none">
                        {MONTHS.map((_, mi) => (
                          <div key={mi} className="border-l border-gray-100 h-full" />
                        ))}
                      </div>
                      <GanttBar entry={entry} year={year} />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* ── Capacity Tab ── */}
      {activeTab === 'capacity' && (
        <div className="bg-white rounded-xl border border-gray-100 shadow-sm overflow-hidden">
          {capLoading ? (
            <div className="flex items-center justify-center py-12 gap-2 text-muted-foreground text-sm">
              <Loader2 className="w-4 h-4 animate-spin" />
              Loading capacity data...
            </div>
          ) : uniqueUsers.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-12 gap-2 text-center">
              <Users className="w-8 h-8 text-muted-foreground" />
              <p className="text-sm text-muted-foreground">No capacity data synced from ARat for {year}.</p>
              <p className="text-xs text-muted-foreground">
                ARat sends capacity records automatically when auditors are assigned.
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <div className="min-w-[800px]">
                {/* Header */}
                <div className="flex border-b border-gray-100">
                  <div className="w-40 flex-shrink-0 px-4 py-2 text-xs font-semibold text-muted-foreground bg-gray-50">
                    Auditor
                  </div>
                  {MONTHS.map(m => (
                    <div key={m} className="flex-1 px-1 py-2 text-center text-xs text-muted-foreground bg-gray-50 border-l border-gray-100">
                      {m}
                    </div>
                  ))}
                  <div className="w-20 flex-shrink-0 px-2 py-2 text-center text-xs text-muted-foreground bg-gray-50 border-l border-gray-100">
                    Avg
                  </div>
                </div>

                {uniqueUsers.map(userId => {
                  const months = capacityByUser[userId];
                  const avgUtil = Object.values(months).reduce((sum, m) => {
                    return sum + (m.available ? m.allocated / m.available : 0);
                  }, 0) / Math.max(1, Object.keys(months).length);

                  return (
                    <div key={userId} className="flex items-center border-b border-gray-50 hover:bg-gray-50/60 transition-colors">
                      <div className="w-40 flex-shrink-0 px-4 py-2">
                        <p className="text-xs font-medium text-foreground truncate">{userId}</p>
                      </div>
                      {Array.from({ length: 12 }, (_, mi) => {
                        const m = months[mi + 1];
                        return (
                          <div key={mi} className="flex-1 px-1 py-2 flex justify-center border-l border-gray-100">
                            {m
                              ? <CapacityBar allocated={m.allocated} available={m.available} />
                              : <span className="text-xs text-gray-300">—</span>
                            }
                          </div>
                        );
                      })}
                      <div className="w-20 flex-shrink-0 px-2 py-2 flex justify-center border-l border-gray-100">
                        <CapacityBar
                          allocated={Object.values(months).reduce((s, m) => s + m.allocated, 0)}
                          available={Object.values(months).reduce((s, m) => s + m.available, 0)}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
