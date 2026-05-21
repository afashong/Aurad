import {
    AlertTriangle,
    CheckCircle2,
    ChevronDown,
    ChevronUp,
    Edit3,
    Eye,
    FileText,
    RefreshCw,
    Save,
    Sparkles,
    XCircle
} from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { api } from '../../../services';
import { auditService } from '../../../services/audit.service';
import { findingsService } from '../../../services/findings.service';
import { Badge } from '../ui/badge';
import { Button } from '../ui/button';
import { Card } from '../ui/card';
import { Input } from '../ui/input';
import { Textarea } from '../ui/textarea';

// ─── Types ───────────────────────────────────────────────────────────────────

interface DraftFinding {
  title: string;
  criteria: string;
  condition: string;
  cause: string;
  consequence: string;
  recommendation: string;
  severity: 'critical' | 'high' | 'medium' | 'low';
  category: string;
  controlReference: string;
}

interface GeneratedResult {
  findings: DraftFinding[];
  count: number;
  generatedAt: string;
  modelUsed: string;
}

// ─── Helpers ─────────────────────────────────────────────────────────────────

function severityColor(s: string): string {
  switch (s) {
    case 'critical': return 'bg-red-100 text-red-700 border-red-200';
    case 'high': return 'bg-orange-100 text-orange-700 border-orange-200';
    case 'medium': return 'bg-yellow-100 text-yellow-700 border-yellow-200';
    case 'low': return 'bg-green-100 text-green-700 border-green-200';
    default: return 'bg-gray-100 text-gray-700 border-gray-200';
  }
}

// ─── Sub-component: Single Finding Card ──────────────────────────────────────

function FindingCard({
  finding,
  onPromote,
  onEdit,
  onDiscard,
  promoted,
}: {
  finding: DraftFinding;
  onPromote: (f: DraftFinding) => void;
  onEdit: (f: DraftFinding) => void;
  onDiscard: () => void;
  promoted: boolean;
}) {
  const [expanded, setExpanded] = useState(false);
  const [editing, setEditing] = useState(false);
  const [editData, setEditData] = useState<DraftFinding>({ ...finding });

  const fiveC = [
    { key: 'criteria' as const, label: 'Criteria', color: 'text-[#003087]' },
    { key: 'condition' as const, label: 'Condition', color: 'text-[#E31E24]' },
    { key: 'cause' as const, label: 'Cause', color: 'text-amber-600' },
    { key: 'consequence' as const, label: 'Consequence', color: 'text-red-600' },
    { key: 'recommendation' as const, label: 'Recommendation', color: 'text-[#00A651]' },
  ];

  if (editing) {
    return (
      <Card className="p-4 border-2 border-[#003087] bg-[#003087]/5 space-y-3">
        <div className="flex items-center justify-between">
          <h4 className="text-sm font-semibold text-[#003087]">Edit Finding</h4>
          <div className="flex gap-2">
            <Button size="sm" className="h-7 text-xs gap-1 bg-[#00A651] hover:bg-[#00A651]/90" onClick={() => { onEdit(editData); setEditing(false); }}>
              <Save className="w-3 h-3" /> Save
            </Button>
            <Button size="sm" variant="ghost" className="h-7 text-xs" onClick={() => { setEditing(false); setEditData({ ...finding }); }}>
              Cancel
            </Button>
          </div>
        </div>

        <Input
          value={editData.title}
          onChange={e => setEditData(prev => ({ ...prev, title: e.target.value }))}
          placeholder="Finding title"
          className="text-sm"
        />

        <div className="grid grid-cols-2 gap-2">
          <Input
            value={editData.severity}
            onChange={e => setEditData(prev => ({ ...prev, severity: e.target.value as any }))}
            placeholder="Severity (critical/high/medium/low)"
            className="text-xs"
          />
          <Input
            value={editData.category}
            onChange={e => setEditData(prev => ({ ...prev, category: e.target.value }))}
            placeholder="Category"
            className="text-xs"
          />
        </div>

        {fiveC.map(c => (
          <div key={c.key} className="space-y-1">
            <label className={`text-xs font-semibold ${c.color}`}>{c.label}</label>
            <Textarea
              value={editData[c.key]}
              onChange={e => setEditData(prev => ({ ...prev, [c.key]: e.target.value }))}
              className="text-xs min-h-[50px]"
            />
          </div>
        ))}

        <Input
          value={editData.controlReference}
          onChange={e => setEditData(prev => ({ ...prev, controlReference: e.target.value }))}
          placeholder="Control reference (e.g., ISO 27001 A.9.4)"
          className="text-xs"
        />
      </Card>
    );
  }

  return (
    <Card className={`p-4 border transition-shadow ${promoted ? 'border-[#00A651] bg-[#00A651]/5' : 'border-gray-200'}`}>
      {/* Header */}
      <div className="flex items-start gap-3">
        <div className={`w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 ${
          promoted ? 'bg-[#00A651]/20' : 'bg-[#E31E24]/10'
        }`}>
          {promoted ? (
            <CheckCircle2 className="w-4 h-4 text-[#00A651]" />
          ) : (
            <FileText className="w-4 h-4 text-[#E31E24]" />
          )}
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <p className="text-sm font-semibold text-foreground">{finding.title}</p>
            <Badge variant="outline" className={`text-xs ${severityColor(finding.severity)}`}>
              {finding.severity}
            </Badge>
            {promoted && (
              <Badge variant="outline" className="text-xs bg-[#00A651]/10 text-[#00A651] border-[#00A651]/30">
                Promoted to official
              </Badge>
            )}
          </div>
          {finding.category && (
            <p className="text-xs text-muted-foreground mt-0.5">{finding.category} · {finding.controlReference}</p>
          )}
        </div>
      </div>

      {/* 5C Expandable */}
      {expanded && (
        <div className="mt-3 space-y-3 border-t border-gray-100 pt-3">
          {fiveC.map(c => (
            <div key={c.key} className="space-y-0.5">
              <p className={`text-xs font-semibold ${c.color}`}>{c.label}</p>
              <p className="text-xs text-muted-foreground leading-relaxed whitespace-pre-wrap">{finding[c.key]}</p>
            </div>
          ))}
        </div>
      )}

      {/* Actions */}
      <div className="flex items-center gap-2 mt-3 pt-2 border-t border-gray-100">
        <Button size="sm" variant="ghost" className="h-7 text-xs gap-1" onClick={() => setExpanded(!expanded)}>
          {expanded ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
          {expanded ? 'Less' : '5C Details'}
        </Button>

        <div className="flex-1" />

        <Button size="sm" variant="outline" className="h-7 text-xs gap-1" onClick={() => { setEditing(true); setEditData({ ...finding }); }}>
          <Edit3 className="w-3 h-3" /> Edit
        </Button>

        {!promoted && (
          <>
            <Button size="sm" className="h-7 text-xs gap-1 bg-[#00A651] hover:bg-[#00A651]/90" onClick={() => onPromote(finding)}>
              <CheckCircle2 className="w-3 h-3" /> Promote
            </Button>
            <Button size="sm" variant="outline" className="h-7 text-xs gap-1 border-red-200 text-red-600 hover:bg-red-50" onClick={onDiscard}>
              <XCircle className="w-3 h-3" /> Discard
            </Button>
          </>
        )}
      </div>
    </Card>
  );
}

// ─── Main Component ──────────────────────────────────────────────────────────

export function DraftFindingsGenerator({ auditId: propAuditId, auditName }: { auditId?: string; auditName?: string }) {
  const [audits, setAudits] = useState<any[]>([]);
  const [selectedAuditId, setSelectedAuditId] = useState(propAuditId || '');
  const [generating, setGenerating] = useState(false);
  const [result, setResult] = useState<GeneratedResult | null>(null);
  const [promotedIds, setPromotedIds] = useState<Set<number>>(new Set());
  const [error, setError] = useState<string | null>(null);
  const [maxFindings, setMaxFindings] = useState(5);

  // Load audits for selector
  useEffect(() => {
    auditService.getAudits({ limit: 100 }).then(res => {
      if (res.data?.audits) {
        setAudits(res.data.audits);
        if (!selectedAuditId && res.data.audits.length > 0) {
          setSelectedAuditId(res.data.audits[0].id);
        }
      }
    }).catch(() => {});
  }, []);

  const handleGenerate = useCallback(async () => {
    if (!selectedAuditId) return;
    setGenerating(true);
    setError(null);
    try {
      const res = await api.post<GeneratedResult>('/findings/draft/generate', {
        auditId: selectedAuditId,
        maxFindings,
      });
      if (res.data) {
        setResult(res.data);
        setPromotedIds(new Set());
      }
    } catch (e: any) {
      setError(e.message || 'Failed to generate draft findings');
    } finally {
      setGenerating(false);
    }
  }, [selectedAuditId, maxFindings]);

  const handlePromote = useCallback(async (finding: DraftFinding, index: number) => {
    try {
      // Create the finding via the regular findings API
      // Embed 5C structure into description
      const description = (
        `**Criteria:** ${finding.criteria}\n\n` +
        `**Condition:** ${finding.condition}\n\n` +
        `**Cause:** ${finding.cause}\n\n` +
        `**Consequence:** ${finding.consequence}\n\n` +
        `**Recommendation:** ${finding.recommendation}`
      );

      await findingsService.create({
        auditId: selectedAuditId,
        title: finding.title,
        description,
        severity: finding.severity,
        category: finding.category,
        controlReference: finding.controlReference,
      });

      setPromotedIds(prev => new Set([...prev, index]));
    } catch (e: any) {
      setError(e.message || 'Failed to promote finding');
    }
  }, [selectedAuditId]);

  const handleEdit = useCallback((finding: DraftFinding, index: number) => {
    // Update the local result — user can then re-promote
    if (result) {
      const updated = [...result.findings];
      updated[index] = finding;
      setResult({ ...result, findings: updated });
    }
  }, [result]);

  const handleDiscard = useCallback((index: number) => {
    if (result) {
      const updated = result.findings.filter((_, i) => i !== index);
      setResult({ ...result, findings: updated, count: updated.length });
    }
  }, [result]);

  return (
    <div className="space-y-4">
      {/* Generator Controls */}
      <Card className="p-4 border-l-4 border-l-[#003087] bg-[#003087]/5">
        <div className="flex items-center gap-3 flex-wrap">
          <div className="flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-[#003087]" />
            <span className="text-sm font-semibold text-[#003087]">AI Findings Generator</span>
          </div>

          {/* Audit selector */}
          <select
            value={selectedAuditId}
            onChange={e => setSelectedAuditId(e.target.value)}
            className="text-sm border border-gray-200 rounded-lg px-3 py-1.5 bg-white text-foreground focus:outline-none focus:ring-1 focus:ring-[#003087]"
          >
            <option value="">Select Audit</option>
            {audits.map((a: any) => (
              <option key={a.id} value={a.id}>{a.auditCode} — {a.name}</option>
            ))}
          </select>

          <div className="flex items-center gap-2">
            <label className="text-xs text-muted-foreground">Max:</label>
            <Input
              type="number"
              min={1}
              max={20}
              value={maxFindings}
              onChange={e => setMaxFindings(Math.min(20, Math.max(1, parseInt(e.target.value) || 1)))}
              className="w-16 h-7 text-xs"
            />
          </div>
          <Button
            size="sm"
            className="h-7 text-xs gap-1 bg-[#003087] hover:bg-[#003087]/90"
            onClick={handleGenerate}
            disabled={generating}
          >
            {generating ? (
              <RefreshCw className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Sparkles className="w-3.5 h-3.5" />
            )}
            {generating ? 'Generating...' : 'Generate Draft Findings'}
          </Button>
        </div>
        <p className="text-xs text-muted-foreground mt-2">
          Synthesizes evidence from Evidence Vault, PreRat risk data, document analysis, and audit metadata
          to draft findings in the 5C structure (Criteria, Condition, Cause, Consequence, Recommendation).
        </p>
      </Card>

      {/* Error */}
      {error && (
        <Card className="p-3 border border-red-200 bg-red-50 flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 text-red-500 flex-shrink-0" />
          <p className="text-xs text-red-700">{error}</p>
        </Card>
      )}

      {/* Results */}
      {result && result.findings.length > 0 && (
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <p className="text-xs text-muted-foreground">
              {result.count} draft finding{result.count !== 1 ? 's' : ''} generated
              {result.modelUsed && ` using ${result.modelUsed}`}
            </p>
            <p className="text-xs text-muted-foreground">
              {promotedIds.size} promoted to official
            </p>
          </div>
          {result.findings.map((f, i) => (
            <FindingCard
              key={i}
              finding={f}
              onPromote={(finding) => handlePromote(finding, i)}
              onEdit={(finding) => handleEdit(finding, i)}
              onDiscard={() => handleDiscard(i)}
              promoted={promotedIds.has(i)}
            />
          ))}
        </div>
      )}

      {result && result.findings.length === 0 && (
        <Card className="p-6 text-center border border-dashed border-gray-300">
          <Eye className="w-8 h-8 text-muted-foreground mx-auto mb-2" />
          <p className="text-sm font-semibold text-foreground">No findings generated</p>
          <p className="text-xs text-muted-foreground mt-1">
            The AI did not identify sufficient gaps to warrant findings based on available evidence.
          </p>
        </Card>
      )}
    </div>
  );
}
