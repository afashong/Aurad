import { useState, useEffect } from 'react';
import {
  ShieldCheck, TrendingUp, TrendingDown, Minus, AlertTriangle,
  Clock, FileCheck, RefreshCw, CheckCircle2, XCircle
} from 'lucide-react';
import { Card } from '../ui/card';
import { Badge } from '../ui/badge';
import { Button } from '../ui/button';
import { RadialBarChart, RadialBar, PolarAngleAxis, ResponsiveContainer } from 'recharts';
import { api } from '../../../services/api';

interface ComplianceData {
  overall_score: number;
  grade: string;
  trend: number;
  dimensions: {
    audit_progress: number;
    finding_resolution: number;
    on_time_rate: number;
    report_approval: number;
  };
  by_type: {
    type: string;
    score: number;
    grade: string;
    audits: number;
    findings: number;
    open_findings: number;
  }[];
  kpis: {
    open_critical: number;
    open_high: number;
    overdue_audits: number;
    pending_reports: number;
    total_audits: number;
    completed_audits: number;
  };
}

function scoreColor(score: number) {
  if (score >= 90) return { text: 'text-[#D4AF37]', bg: 'bg-[#D4AF37]', hex: '#D4AF37' };
  if (score >= 75) return { text: 'text-[#00A651]', bg: 'bg-[#00A651]', hex: '#00A651' };
  if (score >= 60) return { text: 'text-[#003087]', bg: 'bg-[#003087]', hex: '#003087' };
  if (score >= 45) return { text: 'text-amber-500', bg: 'bg-amber-500', hex: '#F59E0B' };
  return { text: 'text-[#E31E24]', bg: 'bg-[#E31E24]', hex: '#E31E24' };
}

function gradeLabel(grade: string) {
  const labels: Record<string, string> = {
    A: 'Excellent', B: 'Good', C: 'Fair', D: 'Needs Work', F: 'Critical'
  };
  return labels[grade] || grade;
}

const DIMENSIONS = [
  { key: 'audit_progress',     label: 'Audit Progress',    icon: CheckCircle2, weight: '25%' },
  { key: 'finding_resolution', label: 'Finding Resolution', icon: ShieldCheck,  weight: '35%' },
  { key: 'on_time_rate',       label: 'On-Time Rate',       icon: Clock,        weight: '20%' },
  { key: 'report_approval',    label: 'Report Approval',    icon: FileCheck,    weight: '20%' },
];

export function ComplianceScore() {
  const [data, setData] = useState<ComplianceData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.get<ComplianceData>('/audits/compliance-score');
      if (res.data) setData(res.data);
      else setError(res.error || 'Failed to load');
    } catch {
      setError('Failed to load compliance score');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="h-64 bg-white/70 rounded-2xl animate-pulse" />
        <div className="grid grid-cols-2 gap-4">
          {[1,2,3,4].map(i => <div key={i} className="h-28 bg-white/70 rounded-xl animate-pulse" />)}
        </div>
      </div>
    );
  }

  if (error || !data) {
    return (
      <Card className="p-8 text-center">
        <XCircle className="w-10 h-10 text-[#E31E24] mx-auto mb-3" />
        <p className="text-muted-foreground mb-4">{error || 'No data available'}</p>
        <Button onClick={load} variant="outline" size="sm">Retry</Button>
      </Card>
    );
  }

  const col = scoreColor(data.overall_score);
  const radialData = [{ value: data.overall_score, fill: col.hex }];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-[#003087]">Compliance Health</h2>
          <p className="text-sm text-muted-foreground mt-0.5">Real-time audit compliance score for your scope</p>
        </div>
        <Button onClick={load} variant="outline" size="sm" className="gap-2">
          <RefreshCw className="w-4 h-4" />
          Refresh
        </Button>
      </div>

      {/* Score Hero + KPIs */}
      <div className="grid grid-cols-3 gap-4">
        {/* Dial */}
        <Card className="col-span-1 p-6 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)] flex flex-col items-center justify-center">
          <div className="relative w-40 h-40">
            <ResponsiveContainer width="100%" height="100%">
              <RadialBarChart
                cx="50%" cy="50%"
                innerRadius="70%" outerRadius="90%"
                startAngle={225} endAngle={-45}
                data={radialData}
              >
                <PolarAngleAxis type="number" domain={[0, 100]} tick={false} />
                <RadialBar dataKey="value" cornerRadius={8} background={{ fill: '#F3F4F6' }} />
              </RadialBarChart>
            </ResponsiveContainer>
            <div className="absolute inset-0 flex flex-col items-center justify-center">
              <span className={`text-4xl font-black ${col.text}`}>{data.overall_score}</span>
              <span className="text-xs text-muted-foreground">/ 100</span>
            </div>
          </div>
          <div className="text-center mt-2">
            <Badge className={`${col.bg} text-white text-sm px-3 py-1`}>
              Grade {data.grade} — {gradeLabel(data.grade)}
            </Badge>
            <div className="flex items-center justify-center gap-1 mt-2 text-xs text-muted-foreground">
              {data.trend > 0 ? (
                <><TrendingUp className="w-3.5 h-3.5 text-[#00A651]" /><span className="text-[#00A651]">+{data.trend}% vs last month</span></>
              ) : data.trend < 0 ? (
                <><TrendingDown className="w-3.5 h-3.5 text-[#E31E24]" /><span className="text-[#E31E24]">{data.trend}% vs last month</span></>
              ) : (
                <><Minus className="w-3.5 h-3.5" /><span>No trend data yet</span></>
              )}
            </div>
          </div>
        </Card>

        {/* KPI grid */}
        <div className="col-span-2 grid grid-cols-2 gap-3">
          {[
            {
              label: 'Open Critical', value: data.kpis.open_critical,
              icon: AlertTriangle, color: '#E31E24',
              sub: 'findings requiring immediate action'
            },
            {
              label: 'Open High', value: data.kpis.open_high,
              icon: AlertTriangle, color: '#FF6B00',
              sub: 'high-severity findings open'
            },
            {
              label: 'Overdue Audits', value: data.kpis.overdue_audits,
              icon: Clock, color: data.kpis.overdue_audits > 0 ? '#E31E24' : '#00A651',
              sub: 'past target completion date'
            },
            {
              label: 'Pending Reports', value: data.kpis.pending_reports,
              icon: FileCheck, color: data.kpis.pending_reports > 0 ? '#D4AF37' : '#00A651',
              sub: 'awaiting review or approval'
            },
          ].map((kpi) => (
            <Card
              key={kpi.label}
              className="p-4 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]"
            >
              <div className="flex items-start justify-between">
                <div>
                  <p className="text-xs text-muted-foreground font-medium">{kpi.label}</p>
                  <p className="text-3xl font-black mt-1" style={{ color: kpi.color }}>{kpi.value}</p>
                  <p className="text-xs text-muted-foreground mt-1">{kpi.sub}</p>
                </div>
                <div className="w-9 h-9 rounded-lg flex items-center justify-center" style={{ backgroundColor: `${kpi.color}15` }}>
                  <kpi.icon className="w-5 h-5" style={{ color: kpi.color }} />
                </div>
              </div>
            </Card>
          ))}
        </div>
      </div>

      {/* Dimension breakdown */}
      <Card className="p-6 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
        <h3 className="font-semibold text-[#003087] mb-4">Score Dimensions</h3>
        <div className="grid grid-cols-2 gap-4">
          {DIMENSIONS.map((dim) => {
            const val = data.dimensions[dim.key as keyof typeof data.dimensions];
            const c = scoreColor(val);
            return (
              <div key={dim.key} className="flex items-center gap-4 p-3 bg-gray-50 rounded-xl">
                <div className="w-10 h-10 rounded-lg bg-[#003087]/10 flex items-center justify-center flex-shrink-0">
                  <dim.icon className="w-5 h-5 text-[#003087]" />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between mb-1.5">
                    <span className="text-sm font-medium text-foreground">{dim.label}</span>
                    <div className="flex items-center gap-2">
                      <span className="text-xs text-muted-foreground">{dim.weight}</span>
                      <span className={`text-sm font-bold ${c.text}`}>{val}%</span>
                    </div>
                  </div>
                  <div className="w-full h-2 bg-gray-200 rounded-full overflow-hidden">
                    <div
                      className="h-full rounded-full transition-all duration-700"
                      style={{ width: `${val}%`, backgroundColor: c.hex }}
                    />
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </Card>

      {/* By audit type */}
      {data.by_type.length > 0 && (
        <Card className="p-6 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
          <h3 className="font-semibold text-[#003087] mb-4">Score by Audit Type</h3>
          <div className="space-y-3">
            {data.by_type.map((t) => {
              const c = scoreColor(t.score);
              return (
                <div key={t.type} className="flex items-center gap-4 p-3 rounded-xl border border-gray-100 hover:border-[#003087]/20 transition-colors">
                  <div className="w-10 h-10 rounded-lg flex items-center justify-center font-bold text-sm" style={{ backgroundColor: `${c.hex}15`, color: c.hex }}>
                    {t.grade}
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between mb-1.5">
                      <span className="text-sm font-medium">{t.type}</span>
                      <div className="flex items-center gap-3 text-xs text-muted-foreground">
                        <span>{t.audits} audit{t.audits !== 1 ? 's' : ''}</span>
                        {t.open_findings > 0 && (
                          <span className="text-amber-600 font-medium">{t.open_findings} open</span>
                        )}
                        <span className={`font-bold text-sm ${c.text}`}>{t.score}%</span>
                      </div>
                    </div>
                    <div className="w-full h-2 bg-gray-100 rounded-full overflow-hidden">
                      <div
                        className="h-full rounded-full transition-all duration-700"
                        style={{ width: `${t.score}%`, backgroundColor: c.hex }}
                      />
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </Card>
      )}

      {/* Completion stats */}
      <Card className="p-4 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
        <div className="flex items-center justify-between text-sm">
          <div className="flex items-center gap-2 text-muted-foreground">
            <CheckCircle2 className="w-4 h-4 text-[#00A651]" />
            <span>
              <strong className="text-foreground">{data.kpis.completed_audits}</strong> of{' '}
              <strong className="text-foreground">{data.kpis.total_audits}</strong> audits completed
            </span>
          </div>
          <div className="text-xs text-muted-foreground italic">
            Weighted: progress 25% · findings 35% · on-time 20% · reports 20%
          </div>
        </div>
      </Card>
    </div>
  );
}
