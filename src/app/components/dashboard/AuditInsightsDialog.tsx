/**
 * AuditInsightsDialog
 * Per-audit AI risk summary + ARat risk assessment panel
 */
import { useState, useEffect, useRef } from 'react';
import {
  X, Sparkles, AlertTriangle, TrendingUp, TrendingDown, Minus,
  RefreshCw, ExternalLink, Loader2, ShieldAlert, CheckCircle2,
  BarChart3, Users, ArrowRight
} from 'lucide-react';
import { Button } from '../ui/button';
import { Badge } from '../ui/badge';
import { aiService } from '../../../services/ai.service';
import { integrationService, ARatRiskAssessment } from '../../../services/integration.service';

interface Audit {
  id?: string;
  name: string;
  code?: string;
  auditCode?: string;
  phase?: string;
  risk?: string;
  riskLevel?: string;
  department?: string;
  auditType?: string;
  progress?: number;
  findingsCount?: number;
}

interface Props {
  audit: Audit;
  onClose: () => void;
}

export function AuditInsightsDialog({ audit, onClose }: Props) {
  const [aiText, setAiText] = useState('');
  const [aiSources, setAiSources] = useState<any[]>([]);
  const [aiLoading, setAiLoading] = useState(true);
  const [aiError, setAiError] = useState<string | null>(null);

  const [aratData, setAratData] = useState<ARatRiskAssessment | null>(null);
  const [aratLoading, setAratLoading] = useState(false);
  const [aratError, setAratError] = useState<string | null>(null);
  const [syncing, setSyncing] = useState(false);

  const abortRef = useRef(false);

  const auditCode = audit.auditCode || audit.code || '';
  const riskLevel = audit.risk || audit.riskLevel || 'Unknown';
  const riskColor =
    riskLevel === 'High' ? 'text-[#E31E24]' :
    riskLevel === 'Medium' ? 'text-[#D4AF37]' :
    'text-[#00A651]';

  // Stream AI insights
  useEffect(() => {
    abortRef.current = false;
    setAiLoading(true);
    setAiText('');
    setAiError(null);

    const prompt =
      `Provide a concise risk and control insights summary for the following audit:\n` +
      `Audit: ${audit.name}\n` +
      `Code: ${auditCode}\n` +
      `Phase: ${audit.phase || 'Unknown'}\n` +
      `Risk Level: ${riskLevel}\n` +
      `Department: ${audit.department || 'General'}\n` +
      `Type: ${audit.auditType || 'General'}\n` +
      `Progress: ${audit.progress ?? 0}%\n` +
      `Open Findings: ${audit.findingsCount ?? 0}\n\n` +
      `Focus on: key risk areas, control weaknesses, recommended actions, and critical observations.`;

    aiService.chatStream(
      prompt,
      [],
      {
        currentAudit: {
          code: auditCode,
          name: audit.name,
          type: audit.auditType,
          department: audit.department,
          phase: audit.phase,
          risk: riskLevel,
        },
        taskType: 'risk_insights',
      },
      (token) => {
        if (!abortRef.current) setAiText((prev) => prev + token);
      },
      (sources) => {
        if (!abortRef.current) {
          setAiSources(sources || []);
          setAiLoading(false);
        }
      },
      (err: string) => {
        if (!abortRef.current) {
          setAiError(err || 'Failed to load insights');
          setAiLoading(false);
        }
      }
    );

    return () => { abortRef.current = true; };
  }, [audit.id, auditCode]);

  // Fetch ARat risk assessment if we have an audit ID
  useEffect(() => {
    if (!audit.id) return;
    setAratLoading(true);
    setAratError(null);

    integrationService.getARatRiskAssessment(audit.id).then((res) => {
      if (res.data?.success && res.data.assessment) {
        setAratData(res.data);
      } else {
        setAratError('Not yet assessed in ARat');
      }
    }).catch(() => {
      setAratError('ARat unavailable');
    }).finally(() => setAratLoading(false));
  }, [audit.id]);

  const handleSyncToARat = async () => {
    if (!audit.id) return;
    setSyncing(true);
    try {
      const res = await integrationService.syncAuditToARat(audit.id);
      if (res.data?.success && res.data.riskAssessment) {
        setAratData({ success: true, assessment: res.data.riskAssessment });
        setAratError(null);
      } else {
        setAratError(res.data?.error || 'Sync failed');
      }
    } catch {
      setAratError('Sync failed — ARat may be unavailable');
    } finally {
      setSyncing(false);
    }
  };

  const handleOpenInARat = async () => {
    try {
      await integrationService.openExternalApp('arat', { auditId: audit.id, riskCategory: 'general' });
    } catch {
      // fallback handled inside openExternalApp
    }
  };

  const riskScoreColor = (score: number) => {
    if (score >= 75) return 'text-[#E31E24]';
    if (score >= 50) return 'text-[#D4AF37]';
    return 'text-[#00A651]';
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm p-4">
      <div className="bg-white rounded-xl shadow-2xl w-full max-w-2xl max-h-[90vh] flex flex-col">
        {/* Header */}
        <div className="flex items-start justify-between p-5 border-b border-gray-100">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <Sparkles className="w-5 h-5 text-[#D4AF37]" />
              <h2 className="text-lg font-bold text-[#003087]">AI Insights</h2>
              <Badge variant="outline" className={`text-xs ${riskColor} border-current`}>
                {riskLevel} Risk
              </Badge>
            </div>
            <p className="text-sm text-muted-foreground font-medium">{audit.name}</p>
            <p className="text-xs text-muted-foreground">{auditCode} · {audit.phase || 'Unknown phase'}</p>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg hover:bg-gray-100 transition-colors"
          >
            <X className="w-5 h-5 text-muted-foreground" />
          </button>
        </div>

        {/* Scrollable Body */}
        <div className="flex-1 overflow-y-auto p-5 space-y-5">

          {/* AI Insights Panel */}
          <div className="rounded-lg border border-[#003087]/20 bg-[#003087]/3 p-4">
            <div className="flex items-center gap-2 mb-3">
              <Sparkles className="w-4 h-4 text-[#003087]" />
              <h3 className="text-sm font-semibold text-[#003087]">AI Risk & Control Summary</h3>
            </div>

            {aiLoading && !aiText && (
              <div className="flex items-center gap-2 text-muted-foreground text-sm py-4">
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Generating insights...</span>
              </div>
            )}

            {aiError && !aiText && (
              <div className="flex items-center gap-2 text-[#E31E24] text-sm py-2">
                <AlertTriangle className="w-4 h-4" />
                <span>{aiError}</span>
              </div>
            )}

            {aiText && (
              <div className="text-sm text-foreground leading-relaxed whitespace-pre-wrap">
                {aiText}
                {aiLoading && (
                  <span className="inline-block w-1.5 h-4 bg-[#003087] ml-0.5 animate-pulse align-middle" />
                )}
              </div>
            )}

            {aiSources.length > 0 && (
              <div className="mt-3 pt-3 border-t border-[#003087]/10">
                <p className="text-xs text-muted-foreground font-medium mb-1.5">Sources</p>
                <div className="flex flex-wrap gap-1.5">
                  {aiSources.slice(0, 4).map((s, i) => (
                    <span key={i} className="text-xs bg-[#003087]/8 text-[#003087] px-2 py-0.5 rounded-full">
                      {s.metadata?.title || s.id || `Source ${i + 1}`}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* ARat Risk Assessment Panel */}
          <div className="rounded-lg border border-amber-200 bg-amber-50/50 p-4">
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2">
                <BarChart3 className="w-4 h-4 text-amber-700" />
                <h3 className="text-sm font-semibold text-amber-900">ARat Risk Assessment</h3>
              </div>
              <div className="flex gap-2">
                {audit.id && (
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={handleSyncToARat}
                    disabled={syncing}
                    className="border-amber-400 text-amber-700 hover:bg-amber-100 h-7 text-xs"
                  >
                    {syncing ? (
                      <Loader2 className="w-3 h-3 mr-1 animate-spin" />
                    ) : (
                      <RefreshCw className="w-3 h-3 mr-1" />
                    )}
                    Sync
                  </Button>
                )}
                <Button
                  size="sm"
                  onClick={handleOpenInARat}
                  className="bg-amber-600 hover:bg-amber-700 text-white h-7 text-xs"
                >
                  <ExternalLink className="w-3 h-3 mr-1" />
                  Open in ARat
                </Button>
              </div>
            </div>

            {aratLoading && (
              <div className="flex items-center gap-2 text-muted-foreground text-sm py-3">
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Loading ARat assessment...</span>
              </div>
            )}

            {!aratLoading && aratError && (
              <div className="py-3">
                <p className="text-sm text-amber-700 mb-2">{aratError}</p>
                {audit.id && (
                  <p className="text-xs text-muted-foreground">
                    Click <strong>Sync</strong> to push this audit to ARat and receive a risk assessment.
                  </p>
                )}
              </div>
            )}

            {!aratLoading && aratData?.assessment && (
              <div className="space-y-3">
                {/* Score */}
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-xs text-muted-foreground mb-0.5">Risk Score</p>
                    <p className={`text-2xl font-bold ${riskScoreColor(aratData.assessment.score)}`}>
                      {aratData.assessment.score}
                      <span className="text-sm font-normal text-muted-foreground">/100</span>
                    </p>
                  </div>
                  <Badge
                    className={`
                      ${aratData.assessment.riskLevel === 'High' ? 'bg-[#E31E24]' : ''}
                      ${aratData.assessment.riskLevel === 'Medium' ? 'bg-[#D4AF37]' : ''}
                      ${aratData.assessment.riskLevel === 'Low' ? 'bg-[#00A651]' : 'bg-gray-500'}
                    `}
                  >
                    {aratData.assessment.riskLevel} Risk
                  </Badge>
                </div>

                {/* Risk Factors */}
                {aratData.assessment.factors?.length > 0 && (
                  <div>
                    <p className="text-xs font-medium text-amber-900 mb-1.5">Risk Factors</p>
                    <div className="space-y-1.5">
                      {aratData.assessment.factors.slice(0, 4).map((f, i) => (
                        <div key={i} className="flex items-center justify-between text-xs">
                          <span className="text-foreground">{f.factor}</span>
                          <div className="flex items-center gap-2">
                            <div className="w-20 h-1.5 bg-gray-200 rounded-full overflow-hidden">
                              <div
                                className="h-full bg-amber-500 rounded-full"
                                style={{ width: `${(f.score / 100) * 100}%` }}
                              />
                            </div>
                            <span className="text-muted-foreground w-7 text-right">{f.score}</span>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Recommendations */}
                {aratData.assessment.recommendations?.length > 0 && (
                  <div>
                    <p className="text-xs font-medium text-amber-900 mb-1.5">Recommendations</p>
                    <ul className="space-y-1">
                      {aratData.assessment.recommendations.slice(0, 3).map((rec, i) => (
                        <li key={i} className="flex items-start gap-1.5 text-xs text-foreground">
                          <ArrowRight className="w-3 h-3 text-amber-600 mt-0.5 shrink-0" />
                          {rec}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                <p className="text-xs text-muted-foreground">
                  Last updated: {aratData.assessment.lastUpdated
                    ? new Date(aratData.assessment.lastUpdated).toLocaleString()
                    : 'Unknown'}
                </p>
              </div>
            )}
          </div>

          {/* Quick stats row */}
          <div className="grid grid-cols-3 gap-3">
            <div className="rounded-lg border border-gray-100 p-3 text-center">
              <p className="text-xs text-muted-foreground mb-1">Progress</p>
              <p className="text-lg font-bold text-[#003087]">{audit.progress ?? 0}%</p>
            </div>
            <div className="rounded-lg border border-gray-100 p-3 text-center">
              <p className="text-xs text-muted-foreground mb-1">Findings</p>
              <p className={`text-lg font-bold ${(audit.findingsCount ?? 0) > 0 ? 'text-[#E31E24]' : 'text-[#00A651]'}`}>
                {audit.findingsCount ?? 0}
              </p>
            </div>
            <div className="rounded-lg border border-gray-100 p-3 text-center">
              <p className="text-xs text-muted-foreground mb-1">Phase</p>
              <p className="text-sm font-semibold text-foreground">{audit.phase || '—'}</p>
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="p-4 border-t border-gray-100 flex justify-end gap-2">
          <Button variant="outline" onClick={onClose}>Close</Button>
          <Button
            className="bg-[#003087] hover:bg-[#003087]/90"
            onClick={handleOpenInARat}
          >
            <ExternalLink className="w-4 h-4 mr-2" />
            Open in ARat
          </Button>
        </div>
      </div>
    </div>
  );
}
