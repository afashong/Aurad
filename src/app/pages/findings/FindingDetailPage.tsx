import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  ArrowLeft, AlertTriangle, CheckCircle, Clock, User,
  Calendar, Tag, FileText, Shield,
} from 'lucide-react';
import { Badge } from '../../components/ui/badge';
import { Button } from '../../components/ui/button';
import { findingsService, Finding } from '../../../services/findings.service';

const severityColor: Record<string, string> = {
  low: 'border-[#00A651] text-[#00A651] bg-[#00A651]/5',
  medium: 'border-[#FDB71A] text-[#FDB71A] bg-[#FDB71A]/5',
  high: 'border-[#E31E24] text-[#E31E24] bg-[#E31E24]/5',
  critical: 'border-red-700 text-red-700 bg-red-50',
};

const statusIcon: Record<string, JSX.Element> = {
  open: <Clock className="w-4 h-4 text-[#FDB71A]" />,
  in_progress: <AlertTriangle className="w-4 h-4 text-[#003087]" />,
  resolved: <CheckCircle className="w-4 h-4 text-[#00A651]" />,
  closed: <Shield className="w-4 h-4 text-gray-400" />,
};

export const FindingDetailPage = () => {
  const { findingId } = useParams<{ findingId: string }>();
  const navigate = useNavigate();
  const [finding, setFinding] = useState<Finding | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!findingId) return;
    findingsService.getFinding(findingId)
      .then((res) => {
        if (res) setFinding(res);
        else setError('Finding not found');
      })
      .catch(() => setError('Failed to load finding'))
      .finally(() => setLoading(false));
  }, [findingId]);

  if (loading) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-gray-50 to-gray-100 flex items-center justify-center">
        <div className="text-center">
          <div className="w-8 h-8 border-4 border-[#003087] border-t-transparent rounded-full animate-spin mx-auto mb-2" />
          <p className="text-muted-foreground text-sm">Loading finding…</p>
        </div>
      </div>
    );
  }

  if (error || !finding) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-gray-50 to-gray-100 flex items-center justify-center">
        <div className="text-center">
          <AlertTriangle className="w-12 h-12 text-[#E31E24] mx-auto mb-3" />
          <p className="text-lg font-semibold text-[#003087]">{error ?? 'Finding not found'}</p>
          <Button className="mt-4 bg-[#003087]" onClick={() => navigate(-1)}>Go Back</Button>
        </div>
      </div>
    );
  }

  const severity = finding.severity ?? 'medium';

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-50 to-gray-100 p-6">
      <button
        onClick={() => navigate(-1)}
        className="flex items-center gap-2 text-sm text-muted-foreground hover:text-[#003087] mb-6 transition-colors"
      >
        <ArrowLeft className="w-4 h-4" /> Back
      </button>

      {/* Header card */}
      <div className={`bg-white border-2 rounded-xl p-6 mb-6 shadow-sm ${severityColor[severity]}`}>
        <div className="flex items-start justify-between flex-wrap gap-4">
          <div>
            <div className="flex items-center gap-3 mb-2 flex-wrap">
              <h1 className="text-2xl font-bold text-[#003087]">{finding.title}</h1>
              <Badge variant="outline" className={severityColor[severity]}>
                {severity.toUpperCase()}
              </Badge>
              <div className="flex items-center gap-1">
                {statusIcon[finding.status]}
                <span className="text-sm capitalize text-muted-foreground">
                  {finding.status.replace('_', ' ')}
                </span>
              </div>
            </div>
            {finding.category && (
              <div className="flex items-center gap-1 text-xs text-muted-foreground">
                <Tag className="w-3 h-3" /> {finding.category}
              </div>
            )}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Main content */}
        <div className="md:col-span-2 space-y-6">
          {/* Description */}
          <div className="bg-white border border-gray-200 rounded-xl p-6 shadow-sm">
            <div className="flex items-center gap-2 mb-3">
              <FileText className="w-5 h-5 text-[#003087]" />
              <h2 className="text-base font-semibold text-[#003087]">Description</h2>
            </div>
            <p className="text-sm text-gray-700 leading-relaxed whitespace-pre-wrap">
              {finding.description ?? 'No description provided.'}
            </p>
          </div>

          {/* Remediation */}
          {finding.remediationNotes && (
            <div className="bg-white border border-gray-200 rounded-xl p-6 shadow-sm">
              <div className="flex items-center gap-2 mb-3">
                <CheckCircle className="w-5 h-5 text-[#00A651]" />
                <h2 className="text-base font-semibold text-[#003087]">Remediation Notes</h2>
              </div>
              <p className="text-sm text-gray-700 leading-relaxed whitespace-pre-wrap">
                {finding.remediationNotes}
              </p>
            </div>
          )}
        </div>

        {/* Sidebar */}
        <div className="space-y-4">
          {[
            { icon: User, label: 'Owner', value: finding.ownerName ?? '—' },
            { icon: Calendar, label: 'Reported', value: new Date(finding.createdAt).toLocaleDateString() },
            { icon: Clock, label: 'Remediation Due', value: finding.remediationDeadline ? new Date(finding.remediationDeadline).toLocaleDateString() : '—' },
            { icon: Shield, label: 'Control Ref', value: finding.controlReference ?? '—' },
          ].map(({ icon: Icon, label, value }) => (
            <div key={label} className="bg-white border border-gray-200 rounded-lg p-4 shadow-sm">
              <div className="flex items-center gap-2 mb-1">
                <Icon className="w-4 h-4 text-[#003087]" />
                <span className="text-xs text-muted-foreground">{label}</span>
              </div>
              <p className="text-sm font-semibold text-[#003087]">{value}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
