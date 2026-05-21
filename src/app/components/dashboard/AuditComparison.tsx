import { useState, useEffect } from 'react';
import { GitCompare, TrendingUp, TrendingDown, Minus, RefreshCw, AlertTriangle } from 'lucide-react';
import { Card } from '../ui/card';
import { Badge } from '../ui/badge';
import { Button } from '../ui/button';
import { api } from '../../../services/api';

interface AuditSummary {
  id: string; code: string; name: string; type: string; status: string;
  progress: number; risk_level: string; department: string;
  findings_total: number; findings_critical: number; findings_high: number;
  findings_medium: number; findings_low: number; findings_open: number; findings_closed: number;
  start_date: string | null; target_completion_date: string | null;
  actual_completion_date: string | null; duration_days: number | null;
}

interface Delta { a: number; b: number; delta: number; trend: 'improved' | 'declined' | 'unchanged'; }

interface ComparisonResult {
  audit_a: AuditSummary;
  audit_b: AuditSummary;
  deltas: Record<string, Delta | null>;
}

export function AuditComparison() {
  const [audits, setAudits] = useState<Array<{ id: string; code: string; name: string }>>([]);
  const [refA, setRefA] = useState('');
  const [refB, setRefB] = useState('');
  const [result, setResult] = useState<ComparisonResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    api.get('/audits', { limit: 100 }).then(r => {
      const d = r.data || {};
      setAudits((d.audits || []).map((a: { id: string; auditCode?: string; audit_code?: string; name: string }) => ({ id: a.id, code: a.auditCode || a.audit_code, name: a.name })));
    }).catch(() => {});
  }, []);

  const compare = async () => {
    if (!refA || !refB || refA === refB) { setError('Select two different audits'); return; }
    setLoading(true); setError(''); setResult(null);
    try {
      const res = await api.get('/audits/compare', { a: refA, b: refB });
      if (res.error) throw new Error(res.error);
      setResult(res.data);
    } catch (e: unknown) { setError(e instanceof Error ? e.message : 'Comparison failed'); }
    finally { setLoading(false); }
  };

  const DeltaCell = ({ d, label }: { d: Delta | null; label: string }) => {
    if (!d) return <div className="text-xs text-muted-foreground">—</div>;
    const icon = d.trend === 'improved'
      ? <TrendingUp className="w-3 h-3 text-[#00A651]" />
      : d.trend === 'declined'
        ? <TrendingDown className="w-3 h-3 text-[#E31E24]" />
        : <Minus className="w-3 h-3 text-muted-foreground" />;
    const color = d.trend === 'improved' ? '#00A651' : d.trend === 'declined' ? '#E31E24' : '#6C757D';
    return (
      <div className="flex flex-col gap-1">
        <span className="text-xs text-muted-foreground">{label}</span>
        <div className="flex items-center gap-2">
          <span className="text-sm font-medium">{d.a}</span>
          <span className="text-xs text-muted-foreground">→</span>
          <span className="text-sm font-medium">{d.b}</span>
          <div className="flex items-center gap-0.5" style={{ color }}>
            {icon}
            <span className="text-xs font-medium">{d.delta > 0 ? '+' : ''}{d.delta}</span>
          </div>
        </div>
      </div>
    );
  };

  const riskColor = (r: string) => ({
    critical: '#E31E24', high: '#E31E24', medium: '#D4AF37', low: '#00A651'
  }[r?.toLowerCase()] || '#6C757D');

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <GitCompare className="w-6 h-6 text-[#003087]" />
        <h2 className="text-xl font-semibold text-[#003087]">Audit Comparison</h2>
      </div>

      {/* Selector */}
      <Card className="p-6 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
        <p className="text-sm text-muted-foreground mb-4">Select two audits to compare side-by-side.</p>
        <div className="flex flex-wrap gap-4 items-end">
          <div className="flex-1 min-w-[200px]">
            <label className="text-xs font-medium text-muted-foreground block mb-1">Audit A (Baseline)</label>
            <select
              value={refA}
              onChange={e => setRefA(e.target.value)}
              className="w-full px-3 py-2 border border-gray-200 rounded-lg text-sm focus:outline-none focus:border-[#003087] bg-white"
            >
              <option value="">Select audit…</option>
              {audits.map(a => <option key={a.id} value={a.id}>{a.code} — {a.name}</option>)}
            </select>
          </div>
          <div className="flex-1 min-w-[200px]">
            <label className="text-xs font-medium text-muted-foreground block mb-1">Audit B (Comparison)</label>
            <select
              value={refB}
              onChange={e => setRefB(e.target.value)}
              className="w-full px-3 py-2 border border-gray-200 rounded-lg text-sm focus:outline-none focus:border-[#003087] bg-white"
            >
              <option value="">Select audit…</option>
              {audits.map(a => <option key={a.id} value={a.id}>{a.code} — {a.name}</option>)}
            </select>
          </div>
          <Button
            className="bg-[#003087] hover:bg-[#003087]/90"
            onClick={compare}
            disabled={loading || !refA || !refB || refA === refB}
          >
            {loading ? <><RefreshCw className="w-4 h-4 mr-2 animate-spin" />Comparing…</> : 'Compare'}
          </Button>
        </div>
        {error && (
          <div className="mt-3 flex items-center gap-2 text-[#E31E24] text-sm">
            <AlertTriangle className="w-4 h-4" />{error}
          </div>
        )}
      </Card>

      {result && (
        <>
          {/* Side-by-side header */}
          <div className="grid grid-cols-2 gap-4">
            {[result.audit_a, result.audit_b].map((a, i) => (
              <Card key={i} className={`p-5 border-2 ${i === 0 ? 'border-[#003087]/30' : 'border-[#00A651]/30'} bg-white/70 backdrop-blur-xl`}>
                <div className="flex items-start justify-between mb-2">
                  <Badge className={i === 0 ? 'bg-[#003087]' : 'bg-[#00A651]'}>{i === 0 ? 'A' : 'B'}</Badge>
                  <Badge variant="outline" style={{ borderColor: riskColor(a.risk_level), color: riskColor(a.risk_level) }}>
                    {a.risk_level || 'Unknown'} risk
                  </Badge>
                </div>
                <p className="font-semibold text-foreground text-sm">{a.name}</p>
                <p className="text-xs text-muted-foreground">{a.code} · {a.type?.replace(/_/g, ' ')}</p>
                <div className="mt-3 space-y-1.5">
                  <div className="flex justify-between text-xs">
                    <span className="text-muted-foreground">Status</span>
                    <span className="font-medium capitalize">{a.status}</span>
                  </div>
                  <div className="flex justify-between text-xs">
                    <span className="text-muted-foreground">Progress</span>
                    <span className="font-medium">{a.progress}%</span>
                  </div>
                  <div className="w-full bg-gray-100 rounded-full h-1.5 mt-1">
                    <div className="h-1.5 rounded-full" style={{ width: `${a.progress}%`, backgroundColor: i === 0 ? '#003087' : '#00A651' }} />
                  </div>
                  <div className="flex justify-between text-xs pt-1">
                    <span className="text-muted-foreground">Department</span>
                    <span className="font-medium">{a.department || '—'}</span>
                  </div>
                  {a.duration_days !== null && (
                    <div className="flex justify-between text-xs">
                      <span className="text-muted-foreground">Duration</span>
                      <span className="font-medium">{a.duration_days} days</span>
                    </div>
                  )}
                </div>
              </Card>
            ))}
          </div>

          {/* Findings comparison */}
          <Card className="p-6 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
            <h3 className="font-semibold text-[#003087] mb-4">Findings Delta</h3>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-6">
              <DeltaCell d={result.deltas.findings_total} label="Total Findings" />
              <DeltaCell d={result.deltas.findings_critical} label="Critical" />
              <DeltaCell d={result.deltas.findings_high} label="High" />
              <DeltaCell d={result.deltas.findings_open} label="Open" />
              <DeltaCell d={result.deltas.findings_closed} label="Closed" />
              <DeltaCell d={result.deltas.progress} label="Progress %" />
            </div>
          </Card>

          {/* Duration */}
          {result.deltas.duration_days && (
            <Card className="p-4 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
              <h3 className="font-semibold text-[#003087] mb-3">Timeline</h3>
              <DeltaCell d={result.deltas.duration_days} label="Audit Duration (days)" />
            </Card>
          )}
        </>
      )}
    </div>
  );
}
