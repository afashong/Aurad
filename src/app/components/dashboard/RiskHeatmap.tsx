import {
  TrendingUp,
  TrendingDown,
  AlertTriangle,
  Shield,
  RefreshCw,
  Info,
} from 'lucide-react';
import { Card } from '../ui/card';
import { Badge } from '../ui/badge';
import { Button } from '../ui/button';
import { useState, useEffect, useCallback } from 'react';
import { api } from '../../../services';
import { auditService } from '../../../services/audit.service';
import type { Audit } from '../../../services/audit.service';

// ─── Types ───────────────────────────────────────────────────────────────────

interface RiskFactor {
  name: string;
  score: number;       // 0–100
  level: 'Low' | 'Medium' | 'High' | 'Critical';
  trend?: 'up' | 'down' | 'stable';
  description?: string;
}

interface HeatmapCell {
  likelihood: number;  // 1–5
  impact: number;      // 1–5
  count: number;       // number of risks in this cell
  risks: string[];     // risk names/labels
}

interface HeatmapData {
  matrix: HeatmapCell[][];  // 5×5 grid [likelihood][impact]
  overallScore: number;
  overallLevel: 'Low' | 'Medium' | 'High' | 'Critical';
  factors: RiskFactor[];
  preRatTopRisks: Array<{ area: string; level: string; description: string }>;
  preRatRecommendations: string[];
  aratAssessment?: {
    riskScore: number;
    riskLevel: string;
    factors: string[];
  };
}

// ─── Constants ───────────────────────────────────────────────────────────────

const LIKELIHOOD_LABELS = ['Rare', 'Unlikely', 'Possible', 'Likely', 'Almost Certain'];
const IMPACT_LABELS = ['Negligible', 'Minor', 'Moderate', 'Major', 'Severe'];

function cellColor(count: number): string {
  if (count === 0) return 'bg-gray-50 border-gray-100';
  if (count === 1) return 'bg-green-100 border-green-200';
  if (count <= 2) return 'bg-yellow-100 border-yellow-200';
  if (count <= 4) return 'bg-orange-100 border-orange-200';
  return 'bg-red-100 border-red-200';
}

function riskBadgeColor(level: string): string {
  switch (level) {
    case 'Low': return 'bg-green-100 text-green-700 border-green-200';
    case 'Medium': return 'bg-yellow-100 text-yellow-700 border-yellow-200';
    case 'High': return 'bg-orange-100 text-orange-700 border-orange-200';
    case 'Critical': return 'bg-red-100 text-red-700 border-red-200';
    default: return 'bg-gray-100 text-gray-700 border-gray-200';
  }
}

function overallColor(level: string): string {
  switch (level) {
    case 'Low': return '#00A651';
    case 'Medium': return '#FDB71A';
    case 'High': return '#F97316';
    case 'Critical': return '#E31E24';
    default: return '#6B7280';
  }
}

// ─── Sub-components ──────────────────────────────────────────────────────────

function HeatmapMatrix({ data }: { data: HeatmapData }) {
  const [hoveredCell, setHoveredCell] = useState<HeatmapCell | null>(null);

  // Matrix is indexed [likelihood][impact] but displayed with likelihood on Y-axis (top=5, bottom=1)
  // and impact on X-axis (left=1, right=5)
  const rows = Array.from({ length: 5 }, (_, li) => 5 - li); // 5,4,3,2,1

  return (
    <div className="relative">
      {/* Column headers (Impact) */}
      <div className="ml-28 mb-1 grid grid-cols-5 gap-0.5">
        {IMPACT_LABELS.map((label, i) => (
          <div key={i} className="text-center text-xs font-medium text-muted-foreground py-1">
            {label}
          </div>
        ))}
      </div>

      <div className="flex">
        {/* Row headers (Likelihood) */}
        <div className="w-28 flex flex-col gap-0.5">
          {rows.map((lIdx) => (
            <div key={lIdx} className="h-14 flex items-center justify-end pr-2">
              <div className="text-right">
                <span className="text-xs font-medium text-muted-foreground">{LIKELIHOOD_LABELS[lIdx - 1]}</span>
                <span className="text-xs text-muted-foreground ml-1">({lIdx})</span>
              </div>
            </div>
          ))}
        </div>

        {/* Grid */}
        <div className="flex-1 grid grid-cols-5 grid-rows-5 gap-0.5">
          {rows.map((lIdx) =>
            Array.from({ length: 5 }, (_, iIdx) => {
              const impact = iIdx + 1;
              const cell = data.matrix[lIdx - 1]?.[impact - 1] ?? { likelihood: lIdx, impact, count: 0, risks: [] };
              return (
                <div
                  key={`${lIdx}-${impact}`}
                  className={`h-14 border rounded-sm flex items-center justify-center text-sm font-bold transition-all cursor-pointer hover:scale-105 ${cellColor(cell.count)}`}
                  onMouseEnter={() => setHoveredCell(cell)}
                  onMouseLeave={() => setHoveredCell(null)}
                >
                  {cell.count > 0 ? cell.count : ''}
                </div>
              );
            })
          )}
        </div>
      </div>

      {/* Axis labels */}
      <div className="mt-2 flex justify-between items-center text-xs text-muted-foreground">
        <span>← Impact →</span>
      </div>

      {/* Hover tooltip */}
      {hoveredCell && hoveredCell.count > 0 && (
        <Card className="absolute top-0 right-0 p-3 z-10 bg-white shadow-lg border max-w-xs">
          <p className="text-xs font-semibold text-foreground">
            Likelihood {hoveredCell.likelihood} × Impact {hoveredCell.impact}
          </p>
          <p className="text-xs text-muted-foreground mt-1">
            {hoveredCell.count} risk{hoveredCell.count > 1 ? 's' : ''} in this zone
          </p>
          {hoveredCell.risks.length > 0 && (
            <ul className="text-xs mt-1 space-y-0.5">
              {hoveredCell.risks.map((r, i) => (
                <li key={i} className="text-foreground">• {r}</li>
              ))}
            </ul>
          )}
        </Card>
      )}
    </div>
  );
}

function RiskFactorList({ factors }: { factors: RiskFactor[] }) {
  return (
    <div className="space-y-2">
      {factors.map((f, i) => (
        <div key={i} className="flex items-center gap-3">
          <div className="w-20 text-xs font-medium text-foreground truncate">{f.name}</div>
          <div className="flex-1 h-2 bg-gray-100 rounded-full overflow-hidden">
            <div
              className="h-full rounded-full transition-all duration-500"
              style={{ width: `${f.score}%`, backgroundColor: overallColor(f.level) }}
            />
          </div>
          <Badge variant="outline" className={`text-xs ${riskBadgeColor(f.level)}`}>
            {f.level}
          </Badge>
          {f.trend && (
            <span className="text-xs">
              {f.trend === 'up' && <TrendingUp className="w-3.5 h-3.5 text-red-500" />}
              {f.trend === 'down' && <TrendingDown className="w-3.5 h-3.5 text-green-500" />}
              {f.trend === 'stable' && <span className="text-gray-400">—</span>}
            </span>
          )}
        </div>
      ))}
    </div>
  );
}

// ─── Main Component ──────────────────────────────────────────────────────────

export function RiskHeatmap() {
  const [audits, setAudits] = useState<Audit[]>([]);
  const [selectedAudit, setSelectedAudit] = useState<string>('');
  const [heatmap, setHeatmap] = useState<HeatmapData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    auditService.getAudits({ limit: 100 }).then(res => {
      if (res.data?.audits) {
        setAudits(res.data.audits);
        // Default to first audit with risk data
        const firstWithRisk = res.data.audits.find((a: Audit) => a.riskLevel);
        if (firstWithRisk) setSelectedAudit(firstWithRisk.id);
      }
    }).catch(() => {});
  }, []);

  const loadHeatmap = useCallback(async () => {
    if (!selectedAudit) return;
    setLoading(true);
    setError(null);
    try {
      // Fetch from the prescoping heatmap endpoint
      const res = await api.get<HeatmapData>(`/integrations/prescoping/heatmap/${selectedAudit}`);
      if (res.data) {
        setHeatmap(res.data);
      } else {
        // Build fallback heatmap from audit data
        const audit = audits.find(a => a.id === selectedAudit);
        if (audit) {
          setHeatmap(buildFallbackHeatmap(audit));
        }
      }
    } catch {
      const audit = audits.find(a => a.id === selectedAudit);
      if (audit) {
        setHeatmap(buildFallbackHeatmap(audit));
      } else {
        setError('Failed to load risk heatmap');
      }
    } finally {
      setLoading(false);
    }
  }, [selectedAudit, audits]);

  useEffect(() => {
    loadHeatmap();
  }, [loadHeatmap]);

  // Build a fallback heatmap from basic audit data when the API doesn't return full heatmap
  function buildFallbackHeatmap(audit: Audit): HeatmapData {
    const levelToNum: Record<string, number> = { Low: 1, Medium: 2, High: 3, Critical: 4 };
    const riskLevel = audit.riskLevel || 'Medium';
    const levelNum = levelToNum[riskLevel] ?? 2;

    // Map risk level to a position on the 5×5 matrix
    const likelihoodMap: Record<number, number> = { 1: 2, 2: 3, 3: 4, 4: 5 };
    const impactMap: Record<number, number> = { 1: 1, 2: 2, 3: 3, 4: 4 };

    const matrix: HeatmapCell[][] = Array.from({ length: 5 }, () =>
      Array.from({ length: 5 }, (_, j) => ({ likelihood: 0, impact: j + 1, count: 0, risks: [] }))
    );

    // Place the audit's risk on the matrix
    const lik = likelihoodMap[levelNum] ?? 3;
    const imp = impactMap[levelNum] ?? 2;
    if (lik > 0 && imp > 0) {
      matrix[lik - 1][imp - 1] = {
        likelihood: lik,
        impact: imp,
        count: 1,
        risks: [audit.name],
      };
    }

    const factors: RiskFactor[] = [
      { name: 'Compliance Gap', score: levelNum * 20 + 10, level: riskLevel as any, trend: 'stable' },
      { name: 'Findings Velocity', score: (audit.findingsCount || 0) * 15, level: riskLevel as any, trend: 'up' },
      { name: 'Deadline Proximity', score: 60, level: 'Medium', trend: 'up' },
      { name: 'Auditor Experience', score: 75, level: 'Low', trend: 'down' },
      { name: 'Department History', score: levelNum * 25, level: riskLevel as any, trend: 'stable' },
    ];

    return {
      matrix,
      overallScore: levelNum * 25,
      overallLevel: riskLevel as any,
      factors,
      preRatTopRisks: [],
      preRatRecommendations: [],
    };
  }

  const audit = audits.find(a => a.id === selectedAudit);

  return (
    <div className="space-y-6 pb-8">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#E31E24] flex items-center justify-center">
            <AlertTriangle className="w-5 h-5 text-white" />
          </div>
          <div>
            <h2 className="text-2xl font-bold text-[#003087]">Risk Heatmap</h2>
            <p className="text-sm text-muted-foreground">
              Data-driven risk visualization from ARat + PreRat intelligence
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={selectedAudit}
            onChange={e => setSelectedAudit(e.target.value)}
            className="text-sm border border-gray-200 rounded-lg px-3 py-1.5 bg-white text-foreground focus:outline-none focus:ring-1 focus:ring-[#003087]"
          >
            <option value="">Select Audit</option>
            {audits.map(a => (
              <option key={a.id} value={a.id}>{a.auditCode} — {a.name}</option>
            ))}
          </select>
          <Button size="sm" variant="outline" className="h-8 text-xs gap-1" onClick={loadHeatmap} disabled={loading}>
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </Button>
        </div>
      </div>

      {/* Scope Confirmation Banner */}
      {audit && (
        <Card className="p-4 border-l-4 border-l-[#003087] bg-[#003087]/5">
          <div className="flex items-start gap-3">
            <Shield className="w-5 h-5 text-[#003087] flex-shrink-0 mt-0.5" />
            <div className="flex-1">
              <h3 className="text-sm font-semibold text-[#003087]">
                Confirmed Scope: {audit.auditCode}
              </h3>
              {audit.scope && (
                <p className="text-xs text-muted-foreground mt-1">{audit.scope}</p>
              )}
              {audit.objectives && (
                <div className="mt-2">
                  <p className="text-xs font-medium text-foreground">Objectives:</p>
                  <ul className="text-xs text-muted-foreground mt-0.5 space-y-0.5">
                    {(Array.isArray(audit.objectives) ? audit.objectives : [audit.objectives]).map((obj: any, i: number) => (
                      <li key={i}>• {typeof obj === 'string' ? obj : JSON.stringify(obj)}</li>
                    ))}
                  </ul>
                </div>
              )}
              {audit.riskLevel && (
                <Badge variant="outline" className={`mt-2 text-xs ${riskBadgeColor(audit.riskLevel)}`}>
                  Overall Risk: {audit.riskLevel}
                </Badge>
              )}
            </div>
          </div>
        </Card>
      )}

      {/* Loading */}
      {loading && (
        <div className="grid grid-cols-3 gap-6">
          <Card className="col-span-2 p-6 animate-pulse">
            <div className="h-64 bg-gray-100 rounded" />
          </Card>
          <Card className="p-6 animate-pulse space-y-3">
            <div className="h-4 bg-gray-200 rounded w-3/4" />
            <div className="h-3 bg-gray-100 rounded w-full" />
            <div className="h-3 bg-gray-100 rounded w-5/6" />
          </Card>
        </div>
      )}

      {/* Error */}
      {!loading && error && (
        <Card className="p-6 border border-red-200 bg-red-50">
          <p className="text-sm font-semibold text-red-700">{error}</p>
          <p className="text-xs text-red-600 mt-1">
            The heatmap data may not be available. Check ARat and PreRat connectivity.
          </p>
        </Card>
      )}

      {/* Heatmap Content */}
      {!loading && heatmap && (
        <div className="grid grid-cols-3 gap-6">
          {/* Heatmap Matrix */}
          <Card className="col-span-2 p-6">
            <div className="flex items-center gap-2 mb-4">
              <AlertTriangle className="w-4 h-4 text-[#E31E24]" />
              <h3 className="text-sm font-semibold text-foreground">5×5 Risk Matrix (Ecobank Standard)</h3>
            </div>
            <HeatmapMatrix data={heatmap} />

            {/* Legend */}
            <div className="flex items-center gap-4 mt-4 text-xs text-muted-foreground">
              <div className="flex items-center gap-1"><div className="w-3 h-3 rounded bg-green-100 border border-green-200" />Low (1)</div>
              <div className="flex items-center gap-1"><div className="w-3 h-3 rounded bg-yellow-100 border border-yellow-200" />Medium (2)</div>
              <div className="flex items-center gap-1"><div className="w-3 h-3 rounded bg-orange-100 border border-orange-200" />High (3-4)</div>
              <div className="flex items-center gap-1"><div className="w-3 h-3 rounded bg-red-100 border border-red-200" />Critical (5+)</div>
            </div>
          </Card>

          {/* Risk Factors Sidebar */}
          <div className="space-y-4">
            {/* Overall Score */}
            <Card className="p-4">
              <div className="flex items-center gap-2 mb-2">
                <Info className="w-4 h-4 text-[#003087]" />
                <h3 className="text-sm font-semibold text-foreground">Overall Risk Score</h3>
              </div>
              <div className="text-3xl font-bold" style={{ color: overallColor(heatmap.overallLevel) }}>
                {heatmap.overallScore}
              </div>
              <Badge variant="outline" className={`mt-1 text-xs ${riskBadgeColor(heatmap.overallLevel)}`}>
                {heatmap.overallLevel}
              </Badge>
            </Card>

            {/* Risk Factors */}
            <Card className="p-4">
              <h3 className="text-sm font-semibold text-foreground mb-3">Risk Factor Breakdown</h3>
              <RiskFactorList factors={heatmap.factors} />
            </Card>

            {/* PreRat Insights */}
            {heatmap.preRatTopRisks.length > 0 && (
              <Card className="p-4">
                <h3 className="text-sm font-semibold text-foreground mb-2">PreRat Top Risks</h3>
                <div className="space-y-2">
                  {heatmap.preRatTopRisks.map((r, i) => (
                    <div key={i} className="flex items-start gap-2">
                      <Badge variant="outline" className={`text-xs flex-shrink-0 mt-0.5 ${riskBadgeColor(r.level)}`}>
                        {r.level}
                      </Badge>
                      <div>
                        <p className="text-xs font-medium text-foreground">{r.area}</p>
                        <p className="text-xs text-muted-foreground">{r.description}</p>
                      </div>
                    </div>
                  ))}
                </div>
              </Card>
            )}

            {/* ARat Assessment */}
            {heatmap.aratAssessment && (
              <Card className="p-4">
                <h3 className="text-sm font-semibold text-foreground mb-2">ARat Assessment</h3>
                <div className="text-2xl font-bold" style={{ color: overallColor(heatmap.aratAssessment.riskLevel) }}>
                  {heatmap.aratAssessment.riskScore}
                </div>
                <Badge variant="outline" className={`mt-1 text-xs ${riskBadgeColor(heatmap.aratAssessment.riskLevel)}`}>
                  {heatmap.aratAssessment.riskLevel}
                </Badge>
                {heatmap.aratAssessment.factors.length > 0 && (
                  <div className="mt-2 space-y-0.5">
                    {heatmap.aratAssessment.factors.map((f: string, i: number) => (
                      <p key={i} className="text-xs text-muted-foreground">• {f}</p>
                    ))}
                  </div>
                )}
              </Card>
            )}

            {/* Recommendations */}
            {heatmap.preRatRecommendations.length > 0 && (
              <Card className="p-4 border-l-4 border-l-[#FDB71A] bg-amber-50">
                <h3 className="text-sm font-semibold text-foreground mb-2">Recommendations</h3>
                <ul className="text-xs text-muted-foreground space-y-1">
                  {heatmap.preRatRecommendations.map((r: string, i: number) => (
                    <li key={i}>• {r}</li>
                  ))}
                </ul>
              </Card>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
