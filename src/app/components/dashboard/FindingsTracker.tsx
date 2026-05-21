import { useState, useEffect, useCallback } from 'react';
import { Plus, AlertTriangle, CheckCircle2, Clock, XCircle, ChevronDown, ChevronUp, Filter } from 'lucide-react';
import { Card } from '../ui/card';
import { Badge } from '../ui/badge';
import { Button } from '../ui/button';
import { Input } from '../ui/input';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '../ui/dialog';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../ui/select';
import { useAuth } from '../../../contexts/AuthContext';
import { findingsService } from '../../../services/findings.service';
import type { Finding, FindingSeverity, FindingStatus, CreateFindingRequest } from '../../../services/findings.service';
import { UserRole } from '../../../types/auth';

interface FindingsTrackerProps {
  auditId?: string; // if provided, scoped to that audit
}

const SEVERITY_CONFIG: Record<FindingSeverity, { label: string; color: string; bg: string }> = {
  critical: { label: 'Critical', color: '#E31E24', bg: 'bg-red-50 text-red-700 border-red-200' },
  high:     { label: 'High',     color: '#D4AF37', bg: 'bg-amber-50 text-amber-700 border-amber-200' },
  medium:   { label: 'Medium',   color: '#0052CC', bg: 'bg-blue-50 text-blue-700 border-blue-200' },
  low:      { label: 'Low',      color: '#00A651', bg: 'bg-green-50 text-green-700 border-green-200' },
};

const STATUS_CONFIG: Record<FindingStatus, { label: string; icon: typeof Clock }> = {
  open:        { label: 'Open',        icon: AlertTriangle },
  in_progress: { label: 'In Progress', icon: Clock },
  resolved:    { label: 'Resolved',    icon: CheckCircle2 },
  closed:      { label: 'Closed',      icon: XCircle },
};

const EMPTY_FORM: CreateFindingRequest = {
  auditId: '',
  title: '',
  severity: 'medium',
  description: '',
  category: '',
  controlReference: '',
  remediationDeadline: '',
  remediationNotes: '',
};

export function FindingsTracker({ auditId }: FindingsTrackerProps) {
  const { user, role } = useAuth();
  const [findings, setFindings] = useState<Finding[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [expandedId, setExpandedId] = useState<string | null>(null);

  // Filters
  const [filterSeverity, setFilterSeverity] = useState<string>('all');
  const [filterStatus, setFilterStatus] = useState<string>('all');

  // New finding dialog
  const [dialogOpen, setDialogOpen] = useState(false);
  const [form, setForm] = useState<CreateFindingRequest>({ ...EMPTY_FORM, auditId: auditId || '' });
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await findingsService.getFindings({
        auditId,
        severity: filterSeverity !== 'all' ? filterSeverity as FindingSeverity : undefined,
        status: filterStatus !== 'all' ? filterStatus as FindingStatus : undefined,
        limit: 50,
      });
      setFindings(res.findings);
      setTotal(res.total);
    } catch (e) {
      // silently fail — parent can show error state
    } finally {
      setLoading(false);
    }
  }, [auditId, filterSeverity, filterStatus]);

  useEffect(() => { load(); }, [load]);

  const handleCreate = async () => {
    if (!form.title.trim()) { setFormError('Title is required'); return; }
    if (!form.auditId.trim()) { setFormError('Audit ID is required'); return; }
    setSaving(true);
    setFormError('');
    try {
      const finding = await findingsService.create(form);
      setFindings(prev => [finding, ...prev]);
      setTotal(prev => prev + 1);
      setDialogOpen(false);
      setForm({ ...EMPTY_FORM, auditId: auditId || '' });
    } catch (e: any) {
      setFormError(e?.message || 'Failed to create finding');
    } finally {
      setSaving(false);
    }
  };

  const handleResolve = async (id: string) => {
    try {
      const updated = await findingsService.resolve(id);
      setFindings(prev => prev.map(f => f.id === id ? updated : f));
    } catch {}
  };

  const handleClose = async (id: string) => {
    try {
      const updated = await findingsService.close(id);
      setFindings(prev => prev.map(f => f.id === id ? updated : f));
    } catch {}
  };

  const canClose = role === UserRole.AUDIT_HEAD || role === UserRole.SUPER_ADMIN;

  // Summary counts
  const counts = findings.reduce((acc, f) => {
    acc[f.severity] = (acc[f.severity] || 0) + 1;
    return acc;
  }, {} as Record<string, number>);

  return (
    <Card className="p-6 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
      {/* Header */}
      <div className="flex items-center justify-between mb-5">
        <div>
          <h3 className="font-semibold text-[#003087]">Findings Tracker</h3>
          <p className="text-xs text-muted-foreground mt-0.5">{total} finding{total !== 1 ? 's' : ''}</p>
        </div>
        <Button
          size="sm"
          className="bg-[#003087] hover:bg-[#003087]/90 gap-1.5"
          onClick={() => { setForm({ ...EMPTY_FORM, auditId: auditId || '' }); setDialogOpen(true); }}
        >
          <Plus className="w-3.5 h-3.5" />
          New Finding
        </Button>
      </div>

      {/* Severity summary pills */}
      <div className="flex gap-2 mb-4 flex-wrap">
        {(['critical', 'high', 'medium', 'low'] as FindingSeverity[]).map(s => (
          <span
            key={s}
            className={`text-xs px-2.5 py-1 rounded-full border font-medium ${SEVERITY_CONFIG[s].bg}`}
          >
            {counts[s] || 0} {SEVERITY_CONFIG[s].label}
          </span>
        ))}
      </div>

      {/* Filters */}
      <div className="flex gap-2 mb-4">
        <Select value={filterSeverity} onValueChange={setFilterSeverity}>
          <SelectTrigger className="h-8 text-xs w-36">
            <Filter className="w-3 h-3 mr-1.5" />
            <SelectValue placeholder="Severity" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All Severities</SelectItem>
            <SelectItem value="critical">Critical</SelectItem>
            <SelectItem value="high">High</SelectItem>
            <SelectItem value="medium">Medium</SelectItem>
            <SelectItem value="low">Low</SelectItem>
          </SelectContent>
        </Select>

        <Select value={filterStatus} onValueChange={setFilterStatus}>
          <SelectTrigger className="h-8 text-xs w-36">
            <SelectValue placeholder="Status" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All Statuses</SelectItem>
            <SelectItem value="open">Open</SelectItem>
            <SelectItem value="in_progress">In Progress</SelectItem>
            <SelectItem value="resolved">Resolved</SelectItem>
            <SelectItem value="closed">Closed</SelectItem>
          </SelectContent>
        </Select>
      </div>

      {/* Findings list */}
      <div className="space-y-2 max-h-[420px] overflow-y-auto pr-1">
        {loading ? (
          <div className="text-center text-sm text-muted-foreground py-8">Loading findings…</div>
        ) : findings.length === 0 ? (
          <div className="text-center text-sm text-muted-foreground py-8">No findings yet</div>
        ) : findings.map(finding => {
          const sev = SEVERITY_CONFIG[finding.severity];
          const stat = STATUS_CONFIG[finding.status];
          const StatIcon = stat.icon;
          const isExpanded = expandedId === finding.id;

          return (
            <div key={finding.id} className="border border-gray-100 rounded-lg overflow-hidden">
              {/* Row */}
              <button
                className="w-full flex items-center gap-3 px-4 py-3 hover:bg-gray-50 transition-colors text-left"
                onClick={() => setExpandedId(isExpanded ? null : finding.id)}
              >
                <span
                  className="w-2 h-2 rounded-full flex-shrink-0"
                  style={{ backgroundColor: sev.color }}
                />
                <span className="flex-1 text-sm font-medium text-gray-900 truncate">{finding.title}</span>
                <Badge variant="outline" className={`text-xs ${sev.bg} flex-shrink-0`}>
                  {sev.label}
                </Badge>
                <span className="flex items-center gap-1 text-xs text-muted-foreground flex-shrink-0">
                  <StatIcon className="w-3 h-3" />
                  {stat.label}
                </span>
                {isExpanded ? <ChevronUp className="w-3.5 h-3.5 text-muted-foreground" /> : <ChevronDown className="w-3.5 h-3.5 text-muted-foreground" />}
              </button>

              {/* Expanded detail */}
              {isExpanded && (
                <div className="px-4 pb-4 border-t border-gray-100 bg-gray-50/50 space-y-3 text-sm">
                  {finding.description && (
                    <p className="text-gray-600 mt-3">{finding.description}</p>
                  )}
                  <div className="grid grid-cols-2 gap-x-6 gap-y-1.5 text-xs text-muted-foreground">
                    {finding.category && <span><strong>Category:</strong> {finding.category}</span>}
                    {finding.controlReference && <span><strong>Control:</strong> {finding.controlReference}</span>}
                    {finding.ownerName && <span><strong>Owner:</strong> {finding.ownerName}</span>}
                    {finding.remediationDeadline && <span><strong>Deadline:</strong> {finding.remediationDeadline}</span>}
                  </div>
                  {finding.remediationNotes && (
                    <p className="text-xs text-gray-500 italic">{finding.remediationNotes}</p>
                  )}
                  {/* Actions */}
                  <div className="flex gap-2 pt-1">
                    {finding.status === 'open' || finding.status === 'in_progress' ? (
                      <Button size="sm" variant="outline" className="h-7 text-xs" onClick={() => handleResolve(finding.id)}>
                        <CheckCircle2 className="w-3 h-3 mr-1" /> Mark Resolved
                      </Button>
                    ) : null}
                    {canClose && finding.status === 'resolved' && (
                      <Button size="sm" variant="outline" className="h-7 text-xs" onClick={() => handleClose(finding.id)}>
                        <XCircle className="w-3 h-3 mr-1" /> Close
                      </Button>
                    )}
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* New Finding Dialog */}
      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle className="text-[#003087]">New Finding</DialogTitle>
          </DialogHeader>

          <div className="space-y-4 mt-2">
            {formError && (
              <p className="text-xs text-red-600 bg-red-50 border border-red-200 rounded px-3 py-2">{formError}</p>
            )}

            {!auditId && (
              <div>
                <label className="text-xs font-medium text-gray-700 mb-1 block">Audit ID *</label>
                <Input
                  placeholder="AUD-2026-001"
                  value={form.auditId}
                  onChange={e => setForm(p => ({ ...p, auditId: e.target.value }))}
                  className="h-8 text-sm"
                />
              </div>
            )}

            <div>
              <label className="text-xs font-medium text-gray-700 mb-1 block">Title *</label>
              <Input
                placeholder="e.g. Access control policy not enforced"
                value={form.title}
                onChange={e => setForm(p => ({ ...p, title: e.target.value }))}
                className="h-8 text-sm"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-xs font-medium text-gray-700 mb-1 block">Severity *</label>
                <Select value={form.severity} onValueChange={v => setForm(p => ({ ...p, severity: v as FindingSeverity }))}>
                  <SelectTrigger className="h-8 text-sm"><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="critical">Critical</SelectItem>
                    <SelectItem value="high">High</SelectItem>
                    <SelectItem value="medium">Medium</SelectItem>
                    <SelectItem value="low">Low</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div>
                <label className="text-xs font-medium text-gray-700 mb-1 block">Deadline</label>
                <Input
                  type="date"
                  value={form.remediationDeadline}
                  onChange={e => setForm(p => ({ ...p, remediationDeadline: e.target.value }))}
                  className="h-8 text-sm"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-xs font-medium text-gray-700 mb-1 block">Category</label>
                <Input
                  placeholder="e.g. Access Control"
                  value={form.category}
                  onChange={e => setForm(p => ({ ...p, category: e.target.value }))}
                  className="h-8 text-sm"
                />
              </div>
              <div>
                <label className="text-xs font-medium text-gray-700 mb-1 block">Control Reference</label>
                <Input
                  placeholder="e.g. ISO 27001 A.9.4"
                  value={form.controlReference}
                  onChange={e => setForm(p => ({ ...p, controlReference: e.target.value }))}
                  className="h-8 text-sm"
                />
              </div>
            </div>

            <div>
              <label className="text-xs font-medium text-gray-700 mb-1 block">Description</label>
              <textarea
                placeholder="Describe the finding in detail…"
                value={form.description}
                onChange={e => setForm(p => ({ ...p, description: e.target.value }))}
                rows={3}
                className="w-full text-sm border border-input rounded-md px-3 py-2 resize-none focus:outline-none focus:ring-2 focus:ring-[#003087]/30"
              />
            </div>

            <div>
              <label className="text-xs font-medium text-gray-700 mb-1 block">Remediation Notes</label>
              <textarea
                placeholder="Suggested remediation steps…"
                value={form.remediationNotes}
                onChange={e => setForm(p => ({ ...p, remediationNotes: e.target.value }))}
                rows={2}
                className="w-full text-sm border border-input rounded-md px-3 py-2 resize-none focus:outline-none focus:ring-2 focus:ring-[#003087]/30"
              />
            </div>

            <div className="flex justify-end gap-2 pt-1">
              <Button variant="outline" size="sm" onClick={() => setDialogOpen(false)}>Cancel</Button>
              <Button
                size="sm"
                className="bg-[#003087] hover:bg-[#003087]/90"
                onClick={handleCreate}
                disabled={saving}
              >
                {saving ? 'Saving…' : 'Create Finding'}
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </Card>
  );
}
