import {
  FileText,
  CheckCircle2,
  Sparkles,
  BookOpen,
  ArrowRight,
  Info,
  Plus,
  Trash2,
  X,
  Loader2,
  Upload,
} from 'lucide-react';
import { Card } from '../ui/card';
import { Badge } from '../ui/badge';
import { Button } from '../ui/button';
import { Input } from '../ui/input';
import { useState, useEffect, useRef } from 'react';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '../ui/dialog';
import { reportService } from '../../../services/report.service';
import type { ReportTemplate as ApiTemplate } from '../../../services/report.service';
import { useAuth } from '../../../contexts/AuthContext';

// ─── Types ────────────────────────────────────────────────────────────────────

export interface TemplateSelection {
  id?: string;
  name: string;
  sections: string[];
  reportType?: string;
}

interface Template {
  id: string;
  name: string;
  description: string;
  color: string;
  auditTypes: string[];
  sections: string[];
  pages: string;
  isDefault?: boolean;
  isCustom?: boolean;
  creatorName?: string;
}

const AUDIT_TYPE_OPTIONS = ['Operational', 'Financial', 'Compliance', 'IT', 'Cybersecurity', 'Risk', 'Follow-up', 'Governance', 'Regulatory', 'All Audit Types'];
const REPORT_TYPE_OPTIONS = [
  { value: '', label: '— Any —' },
  { value: 'draft', label: 'Draft' },
  { value: 'interim', label: 'Interim' },
  { value: 'final', label: 'Final' },
  { value: 'summary', label: 'Summary' },
];

function apiToTemplate(t: ApiTemplate): Template {
  return {
    id: t.id,
    name: t.name,
    description: t.description || '',
    color: t.isDefault ? '#003087' : '#D4AF37',
    auditTypes: t.auditTypes,
    sections: t.sections,
    pages: `${t.sections.length} section${t.sections.length !== 1 ? 's' : ''}`,
    isDefault: t.isDefault,
    isCustom: !t.isDefault,
    creatorName: t.creatorName || undefined,
  };
}

// ─── Add Template Modal ────────────────────────────────────────────────────────

interface AddTemplateModalProps {
  open: boolean;
  onClose: () => void;
  onCreated: (tpl: ApiTemplate) => void;
}

function AddTemplateModal({ open, onClose, onCreated }: AddTemplateModalProps) {
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [reportType, setReportType] = useState('');
  const [auditTypes, setAuditTypes] = useState<string[]>([]);
  const [sections, setSections] = useState<string[]>(['']);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const reset = () => {
    setName(''); setDescription(''); setReportType('');
    setAuditTypes([]); setSections(['']); setError('');
  };

  const handleClose = () => { reset(); onClose(); };

  const toggleAuditType = (type: string) =>
    setAuditTypes(prev => prev.includes(type) ? prev.filter(t => t !== type) : [...prev, type]);

  const addSection = () => setSections(prev => [...prev, '']);
  const removeSection = (i: number) => setSections(prev => prev.filter((_, idx) => idx !== i));
  const updateSection = (i: number, val: string) =>
    setSections(prev => prev.map((s, idx) => idx === i ? val : s));

  const handleSubmit = async () => {
    if (!name.trim()) { setError('Template name is required.'); return; }
    const cleanSections = sections.map(s => s.trim()).filter(Boolean);
    if (cleanSections.length === 0) { setError('Add at least one section.'); return; }

    setSaving(true); setError('');
    try {
      const res = await reportService.createTemplate({
        name: name.trim(),
        description: description.trim() || undefined,
        reportType: reportType || undefined,
        sections: cleanSections,
        auditTypes,
      });
      if (res.error) { setError(res.error); return; }
      onCreated(res.data!);
      handleClose();
    } catch (e: any) {
      setError(e.message || 'Failed to save template');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={handleClose}>
      <DialogContent className="max-w-lg max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="text-[#003087]">Add Report Template</DialogTitle>
        </DialogHeader>

        <div className="space-y-4 py-2">
          {error && (
            <p className="text-xs text-[#E31E24] bg-red-50 border border-red-200 rounded px-3 py-2">{error}</p>
          )}

          <div className="space-y-1.5">
            <label className="text-sm font-medium">Template Name *</label>
            <Input placeholder="e.g. Treasury Risk Report" value={name} onChange={e => setName(e.target.value)} />
          </div>

          <div className="space-y-1.5">
            <label className="text-sm font-medium">Description</label>
            <textarea
              className="w-full min-h-[72px] px-3 py-2 rounded-md border border-input bg-background text-sm resize-none"
              placeholder="What is this template used for?"
              value={description}
              onChange={e => setDescription(e.target.value)}
            />
          </div>

          <div className="space-y-1.5">
            <label className="text-sm font-medium">Default Report Type</label>
            <select
              className="w-full h-10 px-3 rounded-md border border-input bg-background text-sm"
              value={reportType}
              onChange={e => setReportType(e.target.value)}
            >
              {REPORT_TYPE_OPTIONS.map(o => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </select>
          </div>

          <div className="space-y-1.5">
            <label className="text-sm font-medium">Applicable Audit Types</label>
            <div className="flex flex-wrap gap-2">
              {AUDIT_TYPE_OPTIONS.map(type => (
                <button
                  key={type}
                  type="button"
                  onClick={() => toggleAuditType(type)}
                  className={`px-2.5 py-1 rounded-full text-xs font-medium border transition-all ${
                    auditTypes.includes(type)
                      ? 'bg-[#003087] text-white border-[#003087]'
                      : 'bg-white text-muted-foreground border-gray-200 hover:border-gray-400'
                  }`}
                >
                  {type}
                </button>
              ))}
            </div>
          </div>

          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <label className="text-sm font-medium">Sections *</label>
              <button type="button" onClick={addSection} className="text-xs text-[#003087] hover:underline flex items-center gap-1">
                <Plus className="w-3 h-3" /> Add section
              </button>
            </div>
            <div className="space-y-2">
              {sections.map((sec, i) => (
                <div key={i} className="flex items-center gap-2">
                  <div className="w-5 h-5 rounded-full bg-[#003087]/10 flex items-center justify-center flex-shrink-0">
                    <span className="text-[10px] font-bold text-[#003087]">{i + 1}</span>
                  </div>
                  <Input
                    placeholder={`Section ${i + 1} name`}
                    value={sec}
                    onChange={e => updateSection(i, e.target.value)}
                    className="flex-1"
                  />
                  {sections.length > 1 && (
                    <button type="button" onClick={() => removeSection(i)} className="text-gray-400 hover:text-[#E31E24] transition-colors">
                      <X className="w-4 h-4" />
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={handleClose} disabled={saving}>Cancel</Button>
          <Button className="bg-[#003087] hover:bg-[#003087]/90" onClick={handleSubmit} disabled={saving}>
            {saving && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
            Save Template
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

// ─── Template Card ─────────────────────────────────────────────────────────────

function TemplateCard({
  tpl,
  onUse,
  onDelete,
  canDelete,
}: {
  tpl: Template;
  onUse: (tpl: Template) => void;
  onDelete?: (tpl: Template) => void;
  canDelete?: boolean;
}) {
  const [expanded, setExpanded] = useState(false);

  return (
    <Card className="flex flex-col border-2 border-gray-200 transition-all hover:shadow-lg">
      <div className="h-1 rounded-t-xl" style={{ backgroundColor: tpl.color }} />

      <div className="p-5 flex flex-col gap-3 flex-1">
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-start gap-3">
            <div className="w-10 h-10 rounded-lg flex items-center justify-center flex-shrink-0" style={{ backgroundColor: `${tpl.color}15` }}>
              <FileText className="w-5 h-5" style={{ color: tpl.color }} />
            </div>
            <div>
              <p className="text-sm font-semibold text-[#003087] leading-snug">{tpl.name}</p>
              <p className="text-xs text-muted-foreground mt-0.5">{tpl.pages}</p>
            </div>
          </div>
          <div className="flex flex-col gap-1 items-end flex-shrink-0">
            {tpl.isCustom && (
              <Badge variant="outline" className="text-xs border-[#D4AF37] text-[#D4AF37]">Custom</Badge>
            )}
            {tpl.isDefault && (
              <Badge variant="outline" className="text-xs border-[#003087] text-[#003087]">Default</Badge>
            )}
          </div>
        </div>

        <p className="text-xs text-muted-foreground leading-relaxed">{tpl.description}</p>

        {tpl.isCustom && tpl.creatorName && (
          <p className="text-xs text-muted-foreground">Created by {tpl.creatorName}</p>
        )}

        <div className="flex flex-wrap gap-1">
          {tpl.auditTypes.map((type, i) => (
            <Badge key={i} variant="outline" className="text-xs text-muted-foreground border-gray-200">{type}</Badge>
          ))}
        </div>

        <button
          onClick={() => setExpanded(v => !v)}
          className="text-xs text-[#003087] hover:underline flex items-center gap-1 self-start"
        >
          <Info className="w-3 h-3" />
          {expanded ? 'Hide sections' : `View ${tpl.sections.length} section${tpl.sections.length !== 1 ? 's' : ''}`}
        </button>

        {expanded && (
          <div className="bg-gray-50 rounded-lg p-3 space-y-1.5">
            {tpl.sections.map((sec, i) => (
              <div key={i} className="flex items-center gap-2">
                <div className="w-1.5 h-1.5 rounded-full flex-shrink-0" style={{ backgroundColor: tpl.color }} />
                <span className="text-xs text-foreground">{sec}</span>
              </div>
            ))}
          </div>
        )}

        <div className="flex gap-2 mt-auto pt-2">
          <Button
            className="flex-1 gap-1 text-xs h-8"
            style={{ backgroundColor: tpl.color }}
            onClick={() => onUse(tpl)}
          >
            <Sparkles className="w-3 h-3" />
            Use Template
          </Button>
          <Button variant="outline" size="sm" className="h-8 px-2" title="Preview sections" onClick={() => setExpanded(v => !v)}>
            <BookOpen className="w-3.5 h-3.5" />
          </Button>
          {canDelete && onDelete && (
            <Button
              variant="outline"
              size="sm"
              className="h-8 px-2 text-[#E31E24] border-[#E31E24]/30 hover:bg-[#E31E24]/5"
              title="Delete template"
              onClick={() => onDelete(tpl)}
            >
              <Trash2 className="w-3.5 h-3.5" />
            </Button>
          )}
        </div>
      </div>
    </Card>
  );
}

// ─── Main Component ────────────────────────────────────────────────────────────

interface ReportTemplatesProps {
  onGenerateReport?: (template?: TemplateSelection) => void;
}

export function ReportTemplates({ onGenerateReport }: ReportTemplatesProps) {
  const { user } = useAuth();
  const [typeFilter, setTypeFilter] = useState('all');
  const [addOpen, setAddOpen] = useState(false);
  const [templates, setTemplates] = useState<Template[]>([]);
  const [loading, setLoading] = useState(true);
  const [importing, setImporting] = useState(false);
  const [importError, setImportError] = useState('');
  const importRef = useRef<HTMLInputElement>(null);

  const canManageTemplates = user?.role === 'audit_head' || user?.role === 'super_admin';

  useEffect(() => {
    reportService.getTemplates().then(res => {
      if (res.data?.templates) {
        setTemplates(res.data.templates.map(apiToTemplate));
      }
    }).finally(() => setLoading(false));
  }, []);

  // Import a JSON template file and save it to the backend
  const handleImport = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    e.target.value = '';
    setImportError('');
    setImporting(true);
    try {
      const text = await file.text();
      const json = JSON.parse(text);
      // Accept single object or array
      const items: any[] = Array.isArray(json) ? json : [json];
      const created: Template[] = [];
      for (const item of items) {
        if (!item.name || !Array.isArray(item.sections) || item.sections.length === 0) {
          throw new Error(`Each template needs "name" and a non-empty "sections" array.`);
        }
        const res = await reportService.createTemplate({
          name: item.name,
          description: item.description || undefined,
          reportType: item.reportType || undefined,
          sections: item.sections.map(String),
          auditTypes: Array.isArray(item.auditTypes) ? item.auditTypes : [],
        });
        if (res.error) throw new Error(res.error);
        created.push(apiToTemplate(res.data!));
      }
      setTemplates(prev => [...prev, ...created]);
    } catch (err: any) {
      setImportError(err.message || 'Import failed. Check the file format.');
    } finally {
      setImporting(false);
    }
  };

  const customCount = templates.filter(t => t.isCustom).length;
  const auditTypeOptions = ['All', 'Operational', 'Financial', 'Compliance', 'IT', 'Risk', 'Follow-up', 'Governance', 'Custom'];

  const filtered = typeFilter === 'all'
    ? templates
    : typeFilter === 'Custom'
    ? templates.filter(t => t.isCustom)
    : templates.filter(t =>
        t.auditTypes.some(at => at.toLowerCase() === typeFilter.toLowerCase() || at === 'All Audit Types')
      );

  const handleUse = (tpl: Template) => {
    onGenerateReport?.({ id: tpl.id, name: tpl.name, sections: tpl.sections });
  };

  const handleDelete = async (tpl: Template) => {
    if (!tpl.isCustom || !tpl.id) return;
    if (!confirm(`Delete template "${tpl.name}"?`)) return;
    await reportService.deleteTemplate(tpl.id);
    setTemplates(prev => prev.filter(t => t.id !== tpl.id));
  };

  const handleTemplateCreated = (apiTpl: ApiTemplate) => {
    setTemplates(prev => [...prev, apiToTemplate(apiTpl)]);
  };

  return (
    <div className="space-y-6 pb-8">
      {/* Hidden file input */}
      <input
        ref={importRef}
        type="file"
        accept=".json"
        className="hidden"
        onChange={handleImport}
      />

      {/* Header */}
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#003087] flex items-center justify-center">
            <FileText className="w-5 h-5 text-white" />
          </div>
          <div>
            <h2 className="text-2xl font-bold text-[#003087]">Report Templates</h2>
            <p className="text-sm text-muted-foreground">Approved templates for every audit report type</p>
          </div>
        </div>
        {canManageTemplates && (
          <div className="flex items-center gap-2 flex-shrink-0">
            <Button
              variant="outline"
              className="gap-2 border-[#003087] text-[#003087] hover:bg-[#003087]/5"
              onClick={() => importRef.current?.click()}
              disabled={importing}
            >
              {importing ? <Loader2 className="w-4 h-4 animate-spin" /> : <Upload className="w-4 h-4" />}
              Import JSON
            </Button>
            <Button className="bg-[#003087] hover:bg-[#003087]/90 gap-2" onClick={() => setAddOpen(true)}>
              <Plus className="w-4 h-4" />
              Add Template
            </Button>
          </div>
        )}
      </div>

      {/* Import error */}
      {importError && (
        <div className="flex items-start gap-2 p-3 bg-red-50 border border-red-200 rounded-lg">
          <X className="w-4 h-4 text-[#E31E24] flex-shrink-0 mt-0.5" />
          <div className="flex-1">
            <p className="text-xs text-[#E31E24] font-medium">Import failed</p>
            <p className="text-xs text-[#E31E24] mt-0.5">{importError}</p>
          </div>
          <button onClick={() => setImportError('')} className="text-[#E31E24] hover:opacity-70">
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      )}

      {/* Info banner */}
      <Card className="p-3 bg-[#003087]/5 border border-[#003087]/20 flex items-start gap-3">
        <CheckCircle2 className="w-4 h-4 text-[#003087] flex-shrink-0 mt-0.5" />
        <p className="text-xs text-[#003087] leading-relaxed">
          <strong>Approved templates only.</strong> All templates comply with IIA standards.
          Use <em>Use Template</em> to pre-fill your audit data, or click <em>Generate Report</em> to start blank.
          {canManageTemplates && <> Audit Heads can add custom templates using <strong>Add Template</strong>.</>}
        </p>
      </Card>

      {/* Filter */}
      <div className="flex items-center gap-2 flex-wrap">
        <span className="text-xs text-muted-foreground font-medium">Filter by type:</span>
        {auditTypeOptions.map(opt => (
          <button
            key={opt}
            onClick={() => setTypeFilter(opt === 'All' ? 'all' : opt)}
            className={`px-3 py-1 rounded-full text-xs font-medium transition-all border ${
              (opt === 'All' && typeFilter === 'all') || typeFilter === opt
                ? 'bg-[#003087] text-white border-[#003087]'
                : 'bg-white text-muted-foreground border-gray-200 hover:border-gray-400'
            }`}
          >
            {opt}
            {opt === 'Custom' && customCount > 0 && (
              <span className="ml-1 bg-[#D4AF37] text-white rounded-full px-1 text-[10px]">{customCount}</span>
            )}
          </button>
        ))}
      </div>

      {/* Results */}
      <p className="text-xs text-muted-foreground">
        {loading ? 'Loading templates…' : `${filtered.length} template${filtered.length !== 1 ? 's' : ''}`}
      </p>

      {/* Grid */}
      {!loading && filtered.length === 0 && (
        <div className="text-center py-16 text-muted-foreground">
          <FileText className="w-10 h-10 mx-auto mb-3 opacity-30" />
          <p className="text-sm font-medium">No templates found</p>
          <p className="text-xs mt-1">
            {canManageTemplates ? 'Add your first template using the button above.' : 'No templates have been created yet.'}
          </p>
        </div>
      )}

      {!loading && filtered.length > 0 && (
        <div className="grid grid-cols-2 gap-5">
          {filtered.map(tpl => (
            <TemplateCard
              key={tpl.id}
              tpl={tpl}
              onUse={handleUse}
              onDelete={handleDelete}
              canDelete={canManageTemplates && !!tpl.isCustom}
            />
          ))}
        </div>
      )}

      {/* CTA */}
      <Card className="p-5 bg-gradient-to-r from-[#003087]/5 to-[#00A651]/5 border border-[#003087]/20 flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Sparkles className="w-5 h-5 text-[#D4AF37]" />
          <div>
            <p className="text-sm font-semibold text-[#003087]">Ready to generate?</p>
            <p className="text-xs text-muted-foreground">Select a template above or go straight to the report generator.</p>
          </div>
        </div>
        <Button className="gap-2 bg-[#003087] hover:bg-[#003087]/90 flex-shrink-0" onClick={() => onGenerateReport?.()}>
          <Sparkles className="w-4 h-4" />
          Generate Report
          <ArrowRight className="w-3 h-3" />
        </Button>
      </Card>

      <AddTemplateModal open={addOpen} onClose={() => setAddOpen(false)} onCreated={handleTemplateCreated} />
    </div>
  );
}
