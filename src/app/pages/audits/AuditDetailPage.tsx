import { useEffect, useState } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import {
  ArrowLeft, FileText, Calendar, User, AlertTriangle,
  CheckCircle, Clock, BarChart2, Layers, ChevronRight,
} from 'lucide-react';
import { Badge } from '../../components/ui/badge';
import { Button } from '../../components/ui/button';
import { Progress } from '../../components/ui/progress';
import { auditService, Audit } from '../../../services/audit.service';
import { findingsService } from '../../../services/findings.service';

const statusColor: Record<string, string> = {
  planning: 'bg-[#FDB71A]',
  fieldwork: 'bg-[#003087]',
  reporting: 'bg-purple-500',
  completed: 'bg-[#00A651]',
  cancelled: 'bg-gray-400',
};

const riskColor: Record<string, string> = {
  low: 'border-[#00A651] text-[#00A651]',
  medium: 'border-[#FDB71A] text-[#FDB71A]',
  high: 'border-[#E31E24] text-[#E31E24]',
  critical: 'border-red-700 text-red-700',
};

export const AuditDetailPage = () => {
  const { auditId } = useParams<{ auditId: string }>();
  const navigate = useNavigate();
  const [audit, setAudit] = useState<Audit | null>(null);
  const [findings, setFindings] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!auditId) return;
    setLoading(true);
    Promise.all([
      auditService.getAudit(auditId),
      findingsService.getFindings({ auditId, limit: 5 }),
    ])
      .then(([auditRes, findingsRes]) => {
        if (auditRes.data) setAudit(auditRes.data);
        else setError('Audit not found');
        setFindings(findingsRes.findings ?? []);
      })
      .catch(() => setError('Failed to load audit'))
      .finally(() => setLoading(false));
  }, [auditId]);

  if (loading) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-gray-50 to-gray-100 flex items-center justify-center">
        <div className="text-center">
          <div className="w-8 h-8 border-4 border-[#003087] border-t-transparent rounded-full animate-spin mx-auto mb-2" />
          <p className="text-muted-foreground text-sm">Loading audit…</p>
        </div>
      </div>
    );
  }

  if (error || !audit) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-gray-50 to-gray-100 flex items-center justify-center">
        <div className="text-center">
          <AlertTriangle className="w-12 h-12 text-[#E31E24] mx-auto mb-3" />
          <p className="text-lg font-semibold text-[#003087]">{error ?? 'Audit not found'}</p>
          <Button className="mt-4 bg-[#003087]" onClick={() => navigate('/dashboard')}>
            Back to Dashboard
          </Button>
        </div>
      </div>
    );
  }

  const status = audit.status ?? 'planning';
  const risk = (audit.riskLevel ?? audit.risk ?? 'medium').toLowerCase();
  const progress = audit.progress ?? 0;

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-50 to-gray-100 p-6">
      {/* Back nav */}
      <button
        onClick={() => navigate(-1)}
        className="flex items-center gap-2 text-sm text-muted-foreground hover:text-[#003087] mb-6 transition-colors"
      >
        <ArrowLeft className="w-4 h-4" /> Back
      </button>

      {/* Header */}
      <div className="bg-white border border-gray-200 rounded-xl p-6 mb-6 shadow-sm">
        <div className="flex items-start justify-between">
          <div className="flex-1">
            <div className="flex items-center gap-3 mb-2 flex-wrap">
              <h1 className="text-2xl font-bold text-[#003087]">{audit.name}</h1>
              <Badge className={`${statusColor[status] ?? 'bg-gray-400'} text-white`}>
                {status.charAt(0).toUpperCase() + status.slice(1)}
              </Badge>
              <Badge variant="outline" className={riskColor[risk] ?? ''}>
                {risk.toUpperCase()} RISK
              </Badge>
            </div>
            <p className="text-sm text-muted-foreground mb-1">{audit.auditCode}</p>
            {audit.description && (
              <p className="text-sm text-gray-600 mt-2 max-w-2xl">{audit.description}</p>
            )}
          </div>
          <div className="flex gap-2 ml-4">
            <Link to={`/audits/${auditId}/findings`}>
              <Button variant="outline" className="border-[#003087] text-[#003087]">
                View Findings
              </Button>
            </Link>
          </div>
        </div>

        {/* Progress */}
        <div className="mt-4">
          <div className="flex items-center justify-between text-sm mb-1">
            <span className="text-muted-foreground">{audit.phase ?? 'In Progress'}</span>
            <span className="font-semibold text-[#003087]">{progress}%</span>
          </div>
          <Progress value={progress} className="h-2" />
        </div>
      </div>

      {/* Info grid */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        {[
          { icon: User, label: 'Assigned To', value: audit.assignedTo ?? '—' },
          { icon: Calendar, label: 'Start Date', value: audit.startDate ?? '—' },
          { icon: Clock, label: 'Target Date', value: audit.targetCompletionDate ?? '—' },
          { icon: Layers, label: 'Department', value: audit.department ?? '—' },
        ].map(({ icon: Icon, label, value }) => (
          <div key={label} className="bg-white border border-gray-200 rounded-lg p-4 shadow-sm">
            <div className="flex items-center gap-2 mb-1">
              <Icon className="w-4 h-4 text-[#003087]" />
              <span className="text-xs text-muted-foreground">{label}</span>
            </div>
            <p className="text-sm font-semibold text-[#003087] truncate">{value}</p>
          </div>
        ))}
      </div>

      {/* Findings preview */}
      <div className="bg-white border border-gray-200 rounded-xl p-6 shadow-sm">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <BarChart2 className="w-5 h-5 text-[#003087]" />
            <h2 className="text-lg font-semibold text-[#003087]">Recent Findings</h2>
          </div>
          <Link to={`/audits/${auditId}/findings`}>
            <Button variant="ghost" className="text-[#003087] text-sm">
              View All <ChevronRight className="w-4 h-4 ml-1" />
            </Button>
          </Link>
        </div>

        {findings.length === 0 ? (
          <div className="text-center py-8 text-muted-foreground">
            <FileText className="w-8 h-8 mx-auto mb-2 opacity-30" />
            <p className="text-sm">No findings yet</p>
          </div>
        ) : (
          <div className="space-y-3">
            {findings.map((f: any) => (
              <div key={f.id} className="flex items-center justify-between p-3 border border-gray-100 rounded-lg hover:border-[#003087]/20 transition-colors">
                <div>
                  <p className="text-sm font-medium text-[#003087]">{f.title}</p>
                  <p className="text-xs text-muted-foreground">{f.category ?? 'General'}</p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge
                    variant="outline"
                    className={
                      f.severity === 'critical' ? 'border-red-700 text-red-700' :
                      f.severity === 'high' ? 'border-[#E31E24] text-[#E31E24]' :
                      f.severity === 'medium' ? 'border-[#FDB71A] text-[#FDB71A]' :
                      'border-[#00A651] text-[#00A651]'
                    }
                  >
                    {f.severity}
                  </Badge>
                  {f.status === 'resolved' && <CheckCircle className="w-4 h-4 text-[#00A651]" />}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
