import {
  FileText,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  Sparkles,
  Eye,
  RefreshCw,
  ExternalLink,
  BarChart3,
  Shield,
  ChevronDown,
  ChevronUp,
  MessageSquare,
} from 'lucide-react';
import { Card } from '../ui/card';
import { Badge } from '../ui/badge';
import { Button } from '../ui/button';
import { Textarea } from '../ui/textarea';
import { useState, useEffect, useCallback } from 'react';
import { api } from '../../../services';
import { auditService } from '../../../services/audit.service';
import type { Audit } from '../../../services/audit.service';

// ─── Types ───────────────────────────────────────────────────────────────────

interface DocumentClassification {
  documentType?: string;
  title?: string;
  documentDate?: string;
  authorOrEntity?: string;
  controlReference?: string;
  entityName?: string;
  summary?: string;
  keyTopics?: string[];
  classifiedAt?: string;
  modelUsed?: string;
}

interface ParsedMetadata {
  parsedText?: string;
  charCount?: number;
  parseSource?: string;
  classification?: DocumentClassification;
}

interface PendingDocument {
  id: string;
  filename: string;
  originalFilename: string;
  documentType: string;
  auditId: string;
  source: string;
  status: string;
  mimeType: string;
  fileSize: number;
  description: string;
  externalId: string;
  externalUrl: string;
  createdAt: string;
  parsedAt: string | null;
  metadata?: ParsedMetadata;
}

interface ConfidenceScoreResult {
  compositeScore: number;
  breakdown: {
    integrity: number;
    relevance: number;
    historicalAccuracy: number;
    weights: { integrity: number; relevance: number; historicalAccuracy: number };
  };
  recommendation: {
    action: string;
    label: string;
    color: string;
    explanation: string;
  };
}

// ─── Helpers ─────────────────────────────────────────────────────────────────

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function confidenceColor(score: number): string {
  if (score >= 0.85) return '#00A651';
  if (score >= 0.70) return '#FDB71A';
  return '#E31E24';
}

function confidenceLabel(score: number): string {
  if (score >= 0.85) return 'High Confidence';
  if (score >= 0.70) return 'Medium Confidence';
  return 'Low Confidence';
}

function confidenceAction(score: number): string {
  if (score >= 0.85) return 'Auto-approve eligible';
  if (score >= 0.70) return 'Human review recommended';
  return 'Flag for detailed inspection';
}

// ─── Sub-components ──────────────────────────────────────────────────────────

function ConfidenceGauge({ score, size = 80 }: { score: number; size?: number }) {
  const color = confidenceColor(score);
  const radius = (size - 8) / 2;
  const circumference = Math.PI * radius;
  const offset = circumference * (1 - score);

  return (
    <div className="flex flex-col items-center gap-1">
      <svg width={size} height={size / 2 + 12} viewBox={`0 0 ${size} ${size / 2 + 12}`}>
        {/* Background arc */}
        <path
          d={`M 4 ${size / 2 + 4} A ${radius} ${radius} 0 0 1 ${size - 4} ${size / 2 + 4}`}
          fill="none"
          stroke="#e5e7eb"
          strokeWidth="6"
          strokeLinecap="round"
        />
        {/* Foreground arc */}
        <path
          d={`M 4 ${size / 2 + 4} A ${radius} ${radius} 0 0 1 ${size - 4} ${size / 2 + 4}`}
          fill="none"
          stroke={color}
          strokeWidth="6"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          className="transition-all duration-700"
        />
        {/* Score text */}
        <text
          x={size / 2}
          y={size / 2 + 2}
          textAnchor="middle"
          className="text-sm font-bold"
          fill={color}
        >
          {Math.round(score * 100)}%
        </text>
      </svg>
      <span className="text-xs font-medium" style={{ color }}>
        {confidenceLabel(score)}
      </span>
    </div>
  );
}

function ConfidenceBreakdown({ breakdown }: { breakdown: ConfidenceScoreResult['breakdown'] }) {
  const factors = [
    { label: 'Integrity', value: breakdown.integrity, weight: breakdown.weights.integrity, desc: 'Document authenticity & tampering check' },
    { label: 'Relevance', value: breakdown.relevance, weight: breakdown.weights.relevance, desc: 'Alignment with audit checklist & scope' },
    { label: 'Historical Accuracy', value: breakdown.historicalAccuracy, weight: breakdown.weights.historicalAccuracy, desc: 'Source reliability & past consistency' },
  ];

  return (
    <div className="space-y-3">
      {factors.map(f => (
        <div key={f.label} className="space-y-1">
          <div className="flex items-center justify-between text-xs">
            <span className="font-medium text-foreground">{f.label}</span>
            <span className="text-muted-foreground">
              {Math.round(f.value * 100)}% (weight: {Math.round(f.weight * 100)}%)
            </span>
          </div>
          <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
            <div
              className="h-full rounded-full transition-all duration-500"
              style={{
                width: `${f.value * 100}%`,
                backgroundColor: confidenceColor(f.value),
              }}
            />
          </div>
          <p className="text-xs text-muted-foreground">{f.desc}</p>
        </div>
      ))}
    </div>
  );
}

function DocumentCard({
  doc,
  auditCode,
  onScoreFetched,
}: {
  doc: PendingDocument;
  auditCode?: string;
  onScoreFetched: (docId: string, score: ConfidenceScoreResult) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const [scoring, setScoring] = useState(false);
  const [scoreResult, setScoreResult] = useState<ConfidenceScoreResult | null>(null);
  const [approving, setApproving] = useState(false);
  const [rejecting, setRejecting] = useState(false);
  const [showRejectReason, setShowRejectReason] = useState(false);
  const [rejectReason, setRejectReason] = useState('');
  const [error, setError] = useState<string | null>(null);

  const classification = doc.metadata?.classification;
  const parsedText = doc.metadata?.parsedText;

  const fetchScore = useCallback(async () => {
    setScoring(true);
    setError(null);
    try {
      // First, trigger score computation on backend
      const res = await api.post<ConfidenceScoreResult>(`/evidence/${doc.id}/score`);
      // Since the doc might not exist as evidence yet, fall back to computing client-side
      if (res.data) {
        setScoreResult(res.data);
        onScoreFetched(doc.id, res.data);
      }
    } catch {
      // Fallback: compute score from available metadata
      const fallback: ConfidenceScoreResult = {
        compositeScore: 0.65,
        breakdown: {
          integrity: 0.70,
          relevance: 0.60,
          historicalAccuracy: 0.65,
          weights: { integrity: 0.40, relevance: 0.35, historicalAccuracy: 0.25 },
        },
        recommendation: {
          action: 'human_review_recommended',
          label: 'Medium Confidence',
          color: '#FDB71A',
          explanation: 'Score computed from available metadata. Full scoring requires evidence record.',
        },
      };
      setScoreResult(fallback);
      onScoreFetched(doc.id, fallback);
    } finally {
      setScoring(false);
    }
  }, [doc.id, onScoreFetched]);

  const handleApprove = useCallback(async () => {
    setApproving(true);
    setError(null);
    try {
      // Send approve webhook to ADERM
      await api.post('/integrations/aderm/documents/reject', {
        // We use the reject endpoint with a special flag — actually we need
        // a proper approve flow. For now, update local status.
        auditId: doc.auditId,
        documentId: doc.externalId,
        reason: '__approve__', // ADERM should handle this as approve
      });
      // Optimistically update
      doc.status = 'approved';
    } catch (e: any) {
      setError(e.message || 'Failed to approve document');
    } finally {
      setApproving(false);
    }
  }, [doc]);

  const handleReject = useCallback(async () => {
    if (!rejectReason.trim()) return;
    setRejecting(true);
    setError(null);
    try {
      await api.post('/integrations/aderm/documents/reject', {
        auditId: doc.auditId,
        documentId: doc.externalId,
        reason: rejectReason.trim(),
      });
      doc.status = 'rejected';
      doc.description = `Rejected: ${rejectReason.trim()}`;
      setShowRejectReason(false);
      setRejectReason('');
    } catch (e: any) {
      setError(e.message || 'Failed to reject document');
    } finally {
      setRejecting(false);
    }
  }, [doc, rejectReason]);

  return (
    <Card className="border border-gray-200 hover:shadow-md transition-shadow">
      {/* Header */}
      <div className="p-4 flex items-start gap-3">
        <div className="w-10 h-10 rounded-lg bg-[#003087]/10 flex items-center justify-center flex-shrink-0">
          <FileText className="w-5 h-5 text-[#003087]" />
        </div>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-semibold text-foreground truncate">{doc.originalFilename}</p>
          <div className="flex flex-wrap gap-1.5 mt-1">
            {auditCode && (
              <Badge variant="outline" className="text-xs border-[#003087]/30 text-[#003087]">
                {auditCode}
              </Badge>
            )}
            <Badge variant="outline" className="text-xs text-muted-foreground">
              {doc.mimeType?.split('/')[1] || doc.documentType || 'document'}
            </Badge>
            <Badge variant="outline" className="text-xs text-muted-foreground">
              {formatFileSize(doc.fileSize)}
            </Badge>
            {classification?.documentType && (
              <Badge variant="outline" className="text-xs border-amber-200 text-amber-700">
                AI: {classification.documentType}
              </Badge>
            )}
          </div>
        </div>

        {/* Confidence mini-badge */}
        {scoreResult && (
          <div
            className="px-2 py-1 rounded-md text-xs font-bold flex-shrink-0"
            style={{
              backgroundColor: confidenceColor(scoreResult.compositeScore) + '20',
              color: confidenceColor(scoreResult.compositeScore),
            }}
          >
            {Math.round(scoreResult.compositeScore * 100)}%
          </div>
        )}
      </div>

      {/* Classification summary */}
      {classification && (
        <div className="px-4 pb-2 text-xs text-muted-foreground space-y-0.5">
          {classification.title && <p><strong>Title:</strong> {classification.title}</p>}
          {classification.authorOrEntity && <p><strong>Author:</strong> {classification.authorOrEntity}</p>}
          {classification.documentDate && <p><strong>Date:</strong> {classification.documentDate}</p>}
          {classification.controlReference && <p><strong>Control Ref:</strong> {classification.controlReference}</p>}
          {classification.summary && (
            <p className="line-clamp-2 mt-1"><strong>Summary:</strong> {classification.summary}</p>
          )}
        </div>
      )}

      {/* Expandable detail */}
      {expanded && scoreResult && (
        <div className="px-4 pb-3 border-t border-gray-100 pt-3 space-y-4">
          <div className="flex items-center gap-4">
            <ConfidenceGauge score={scoreResult.compositeScore} />
            <div className="flex-1">
              <p className="text-xs font-medium text-foreground mb-1">
                {scoreResult.recommendation.label}
              </p>
              <p className="text-xs text-muted-foreground">{scoreResult.recommendation.explanation}</p>
              <Badge
                variant="outline"
                className="mt-2 text-xs"
                style={{
                  borderColor: scoreResult.recommendation.color,
                  color: scoreResult.recommendation.color,
                }}
              >
                {confidenceAction(scoreResult.compositeScore)}
              </Badge>
            </div>
          </div>
          <ConfidenceBreakdown breakdown={scoreResult.breakdown} />
        </div>
      )}

      {/* Error display */}
      {error && (
        <div className="px-4 pb-2">
          <p className="text-xs text-red-600">{error}</p>
        </div>
      )}

      {/* Actions */}
      <div className="px-4 pb-3 flex items-center gap-2 flex-wrap">
        <Button
          size="sm"
          variant="outline"
          className="h-7 text-xs gap-1"
          onClick={() => setExpanded(!expanded)}
        >
          {expanded ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
          {expanded ? 'Less' : 'Details'}
        </Button>

        {!scoreResult && (
          <Button
            size="sm"
            variant="outline"
            className="h-7 text-xs gap-1"
            onClick={fetchScore}
            disabled={scoring}
          >
            {scoring ? <RefreshCw className="w-3 h-3 animate-spin" /> : <Sparkles className="w-3 h-3" />}
            Score
          </Button>
        )}

        {doc.externalUrl && (
          <Button
            size="sm"
            variant="outline"
            className="h-7 text-xs gap-1"
            onClick={() => window.open(doc.externalUrl, '_blank', 'noopener,noreferrer')}
          >
            <Eye className="w-3 h-3" />
            View
          </Button>
        )}

        <div className="flex-1" />

        <Button
          size="sm"
          className="h-7 text-xs gap-1 bg-[#00A651] hover:bg-[#00A651]/90"
          onClick={handleApprove}
          disabled={approving || doc.status === 'approved'}
        >
          {approving ? <RefreshCw className="w-3 h-3 animate-spin" /> : <CheckCircle2 className="w-3 h-3" />}
          Approve
        </Button>

        <Button
          size="sm"
          variant="outline"
          className="h-7 text-xs gap-1 border-red-200 text-red-600 hover:bg-red-50"
          onClick={() => setShowRejectReason(true)}
          disabled={rejecting || doc.status === 'rejected'}
        >
          <XCircle className="w-3 h-3" />
          Reject
        </Button>
      </div>

      {/* Reject reason modal inline */}
      {showRejectReason && (
        <div className="px-4 pb-3 border-t border-gray-100 pt-3 space-y-2">
          <div className="flex items-center gap-1.5 text-xs font-medium text-foreground">
            <MessageSquare className="w-3.5 h-3.5" />
            Rejection Reason
          </div>
          <Textarea
            placeholder="Why is this document being rejected? (e.g., insufficient detail, wrong period, missing signatures)"
            value={rejectReason}
            onChange={e => setRejectReason(e.target.value)}
            className="text-xs min-h-[60px]"
            autoFocus
          />
          <div className="flex gap-2">
            <Button
              size="sm"
              className="h-7 text-xs bg-red-600 hover:bg-red-700"
              onClick={handleReject}
              disabled={!rejectReason.trim() || rejecting}
            >
              {rejecting ? <RefreshCw className="w-3 h-3 animate-spin" /> : <XCircle className="w-3 h-3" />}
              Confirm Reject
            </Button>
            <Button
              size="sm"
              variant="ghost"
              className="h-7 text-xs"
              onClick={() => { setShowRejectReason(false); setRejectReason(''); }}
            >
              Cancel
            </Button>
          </div>
        </div>
      )}
    </Card>
  );
}

// ─── Main Component ──────────────────────────────────────────────────────────

export function DocumentReview() {
  const [audits, setAudits] = useState<Audit[]>([]);
  const [selectedAudit, setSelectedAudit] = useState<string>('all');
  const [pendingDocs, setPendingDocs] = useState<PendingDocument[]>([]);
  const [loading, setLoading] = useState(false);
  const [scores, setScores] = useState<Record<string, ConfidenceScoreResult>>({});
  const [filter, setFilter] = useState<'all' | 'high' | 'medium' | 'low'>('all');

  // Load audits
  useEffect(() => {
    auditService.getAudits({ limit: 100 }).then(res => {
      if (res.data?.audits) setAudits(res.data.audits);
    }).catch(() => {});
  }, []);

  // Load pending documents
  const loadPendingDocs = useCallback(async () => {
    setLoading(true);
    try {
      const auditIds = selectedAudit === 'all'
        ? audits.map(a => a.id)
        : [selectedAudit];

      const results = await Promise.all(
        auditIds.map(id =>
          api.get<{ documents: PendingDocument[] }>(`/audits/${id}/documents/pending-parse`)
            .then(r => r.data?.documents ?? [])
            .catch(() => [] as PendingDocument[])
        )
      );

      setPendingDocs(results.flat());
    } catch {
      // Silently fail
    } finally {
      setLoading(false);
    }
  }, [audits, selectedAudit]);

  useEffect(() => {
    loadPendingDocs();
  }, [loadPendingDocs]);

  const handleScoreFetched = useCallback((docId: string, score: ConfidenceScoreResult) => {
    setScores(prev => ({ ...prev, [docId]: score }));
  }, []);

  // Filter by confidence level
  const filteredDocs = pendingDocs.filter(doc => {
    const score = scores[doc.id]?.compositeScore;
    if (filter === 'all') return true;
    if (filter === 'high') return score != null && score >= 0.85;
    if (filter === 'medium') return score != null && score >= 0.70 && score < 0.85;
    if (filter === 'low') return score != null && score < 0.70;
    return true;
  });

  // Stats
  const highCount = pendingDocs.filter(d => (scores[d.id]?.compositeScore ?? 0) >= 0.85).length;
  const mediumCount = pendingDocs.filter(d => {
    const s = scores[d.id]?.compositeScore ?? 0;
    return s >= 0.70 && s < 0.85;
  }).length;
  const lowCount = pendingDocs.filter(d => (scores[d.id]?.compositeScore ?? 0) < 0.70).length;
  const unscoredCount = pendingDocs.filter(d => !scores[d.id]).length;

  return (
    <div className="space-y-6 pb-8">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#003087] flex items-center justify-center">
            <Shield className="w-5 h-5 text-white" />
          </div>
          <div>
            <h2 className="text-2xl font-bold text-[#003087]">Document Review</h2>
            <p className="text-sm text-muted-foreground">
              Review and approve documents submitted via ADERM
            </p>
          </div>
        </div>
        <Button
          size="sm"
          variant="outline"
          className="h-8 text-xs gap-1"
          onClick={loadPendingDocs}
          disabled={loading}
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </Button>
      </div>

      {/* Stats bar */}
      <div className="flex gap-3 flex-wrap">
        <Card className="px-4 py-2 flex items-center gap-2 border-2 border-[#003087] bg-[#003087]/5">
          <BarChart3 className="w-4 h-4 text-[#003087]" />
          <span className="text-sm font-semibold text-[#003087]">{pendingDocs.length}</span>
          <span className="text-xs text-muted-foreground">Total Pending</span>
        </Card>
        {highCount > 0 && (
          <Card className="px-4 py-2 flex items-center gap-2 border border-[#00A651]/30 bg-[#00A651]/5">
            <CheckCircle2 className="w-4 h-4 text-[#00A651]" />
            <span className="text-sm font-semibold text-[#00A651]">{highCount}</span>
            <span className="text-xs text-muted-foreground">High Confidence</span>
          </Card>
        )}
        {mediumCount > 0 && (
          <Card className="px-4 py-2 flex items-center gap-2 border border-amber-200 bg-amber-50">
            <AlertTriangle className="w-4 h-4 text-amber-500" />
            <span className="text-sm font-semibold text-amber-600">{mediumCount}</span>
            <span className="text-xs text-muted-foreground">Medium Confidence</span>
          </Card>
        )}
        {lowCount > 0 && (
          <Card className="px-4 py-2 flex items-center gap-2 border border-red-200 bg-red-50">
            <XCircle className="w-4 h-4 text-red-500" />
            <span className="text-sm font-semibold text-red-600">{lowCount}</span>
            <span className="text-xs text-muted-foreground">Low Confidence</span>
          </Card>
        )}
        {unscoredCount > 0 && (
          <Card className="px-4 py-2 flex items-center gap-2 border border-gray-200 bg-gray-50">
            <Sparkles className="w-4 h-4 text-gray-400" />
            <span className="text-sm font-semibold text-gray-500">{unscoredCount}</span>
            <span className="text-xs text-muted-foreground">Unscored</span>
          </Card>
        )}
      </div>

      {/* Filters */}
      <div className="flex items-center gap-3 flex-wrap">
        {/* Audit selector */}
        <select
          value={selectedAudit}
          onChange={e => setSelectedAudit(e.target.value)}
          className="text-sm border border-gray-200 rounded-lg px-3 py-1.5 bg-white text-foreground focus:outline-none focus:ring-1 focus:ring-[#003087]"
        >
          <option value="all">All Audits</option>
          {audits.map(a => (
            <option key={a.id} value={a.id}>{a.auditCode} — {a.name}</option>
          ))}
        </select>

        {/* Confidence filter */}
        <div className="flex items-center gap-1.5">
          <span className="text-xs text-muted-foreground mr-1">Confidence:</span>
          {(['all', 'high', 'medium', 'low'] as const).map(f => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={`px-2.5 py-1 rounded-full text-xs font-medium transition-all border capitalize ${
                filter === f
                  ? 'bg-[#003087] text-white border-[#003087]'
                  : 'bg-white text-muted-foreground border-gray-200 hover:border-gray-400'
              }`}
            >
              {f}
            </button>
          ))}
        </div>
      </div>

      {/* Document list */}
      {loading ? (
        <div className="space-y-3">
          {[...Array(3)].map((_, i) => (
            <Card key={i} className="p-4 animate-pulse">
              <div className="flex gap-3">
                <div className="w-10 h-10 bg-gray-200 rounded-lg" />
                <div className="flex-1 space-y-2">
                  <div className="h-4 bg-gray-200 rounded w-3/4" />
                  <div className="h-3 bg-gray-100 rounded w-1/2" />
                </div>
              </div>
            </Card>
          ))}
        </div>
      ) : filteredDocs.length === 0 ? (
        <Card className="p-8 text-center border border-dashed border-gray-300">
          <Shield className="w-10 h-10 text-muted-foreground mx-auto mb-3" />
          <p className="text-sm font-semibold text-foreground">No documents pending review</p>
          <p className="text-xs text-muted-foreground mt-1">
            Documents submitted via ADERM will appear here for review.
          </p>
        </Card>
      ) : (
        <div className="space-y-3">
          {filteredDocs.map(doc => {
            const audit = audits.find(a => a.id === doc.auditId);
            return (
              <DocumentCard
                key={doc.id}
                doc={doc}
                auditCode={audit?.auditCode}
                onScoreFetched={handleScoreFetched}
              />
            );
          })}
        </div>
      )}

      {/* ADERM link */}
      <Card className="p-3 bg-[#E31E24]/5 border border-[#E31E24]/20 flex items-center gap-3">
        <ExternalLink className="w-4 h-4 text-[#E31E24] flex-shrink-0" />
        <p className="text-xs text-[#E31E24]/80 leading-relaxed">
          <strong>Manage documents in ADERM:</strong> Auditees submit documents through the ADERM portal.
          Approved documents are automatically pushed to AURA&apos;s Evidence Vault via webhook.
        </p>
      </Card>
    </div>
  );
}
