/**
 * ActionModals — all CenterColumn action dialogs in one place.
 * Covers: New Audit, Create Workflow, Generate Report, Add User,
 *         Configure Agent, Configure Model, View/Edit User, View Audit.
 */
import { useState, useEffect } from 'react';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '../ui/dialog';
import { Button } from '../ui/button';
import { Input } from '../ui/input';
import { Label } from '../ui/label';
import { Badge } from '../ui/badge';
import { AlertCircle, CheckCircle2, Loader2, Settings, Cpu } from 'lucide-react';
import { auditService, userService, reportService, api } from '../../../services';
import type { CreateAuditRequest } from '../../../services';
import type { CreateUserRequest } from '../../../services';
import { UserRole } from '../../../types/auth';

// ─── helpers ─────────────────────────────────────────────────────────────────

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="space-y-1.5">
      <Label className="text-sm font-medium text-gray-700">{label}</Label>
      {children}
    </div>
  );
}

function ErrMsg({ msg }: { msg: string }) {
  return (
    <div className="flex items-center gap-2 p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700">
      <AlertCircle className="w-4 h-4 flex-shrink-0" />
      {msg}
    </div>
  );
}

// ─── Shared: audit types fetched from /api/audits/types ──────────────────────

interface AuditTypeOption {
  slug: string;
  label: string;
  group: string;
  is_restricted: boolean;
}

function useAuditTypes() {
  const [types, setTypes] = useState<AuditTypeOption[]>([]);
  useEffect(() => {
    api.get<{ types: AuditTypeOption[] }>('/audits/types').then(res => {
      if (res.data?.types) setTypes(res.data.types);
    }).catch(() => {
      // fallback so the form still works offline
      setTypes([
        { slug: 'retail_banking', label: 'Retail Banking', group: 'Business Line', is_restricted: false },
        { slug: 'hr_audit', label: 'Human Resources (HR)', group: 'Business Line', is_restricted: true },
        { slug: 'finance_audit', label: 'Finance', group: 'Business Line', is_restricted: true },
      ]);
    });
  }, []);
  return types;
}

/** Grouped <optgroup> select populated from the API. */
function AuditTypeSelect({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const types = useAuditTypes();
  const groups = Array.from(new Set(types.map(t => t.group)));
  return (
    <select
      className="w-full h-10 px-3 rounded-md border border-input bg-background text-sm"
      value={value}
      onChange={e => onChange(e.target.value)}
    >
      {types.length === 0 && <option value="">Loading…</option>}
      {groups.map(g => (
        <optgroup key={g} label={g}>
          {types.filter(t => t.group === g).map(t => (
            <option key={t.slug} value={t.slug}>{t.label}</option>
          ))}
        </optgroup>
      ))}
    </select>
  );
}

// ─── 1. New Audit ─────────────────────────────────────────────────────────────

interface NewAuditModalProps {
  open: boolean;
  onClose: () => void;
  onCreated: () => void;
  user: any;
}

export function NewAuditModal({ open, onClose, onCreated, user }: NewAuditModalProps) {
  const [form, setForm] = useState<Partial<CreateAuditRequest>>({
    auditType: 'retail_banking', riskLevel: 'medium', status: 'planning',
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const set = (k: keyof CreateAuditRequest, v: string) => setForm(f => ({ ...f, [k]: v }));

  const handleSubmit = async () => {
    if (!form.name?.trim() || !form.auditCode?.trim()) {
      setError('Name and Audit Code are required.');
      return;
    }
    setSaving(true);
    setError('');
    try {
      const res = await auditService.createAudit({
        name: form.name!,
        auditCode: form.auditCode!,
        auditType: form.auditType || 'retail_banking',
        status: 'planning',
        department: form.department || user?.department,
        riskLevel: form.riskLevel,
        startDate: form.startDate,
        targetCompletionDate: form.targetCompletionDate,
        description: form.description,
        scope: form.scope,
      });
      if (res.error) { setError(res.error); return; }
      onCreated();
      onClose();
      setForm({ auditType: 'retail_banking', riskLevel: 'medium', status: 'planning' });
    } catch (e: any) {
      setError(e.message || 'Failed to create audit');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onClose}>
      <DialogContent className="max-w-lg max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="text-[#003087]">Start New Audit</DialogTitle>
        </DialogHeader>
        <div className="space-y-4 py-2">
          {error && <ErrMsg msg={error} />}
          <div className="grid grid-cols-2 gap-4">
            <Field label="Audit Name *">
              <Input placeholder="Q2 IT Controls Review" value={form.name || ''} onChange={e => set('name', e.target.value)} />
            </Field>
            <Field label="Audit Code *">
              <Input placeholder="IT-AUD-2026-001" value={form.auditCode || ''} onChange={e => set('auditCode', e.target.value)} />
            </Field>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <Field label="Audit Type">
              <AuditTypeSelect value={form.auditType || ''} onChange={v => set('auditType', v)} />
            </Field>
            <Field label="Risk Level">
              <select className="w-full h-10 px-3 rounded-md border border-input bg-background text-sm" value={form.riskLevel} onChange={e => set('riskLevel', e.target.value)}>
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="critical">Critical</option>
              </select>
            </Field>
          </div>
          <Field label="Department">
            <Input placeholder="Internal Audit" value={form.department || ''} onChange={e => set('department', e.target.value)} />
          </Field>
          <div className="grid grid-cols-2 gap-4">
            <Field label="Start Date">
              <Input type="date" value={form.startDate || ''} onChange={e => set('startDate', e.target.value)} />
            </Field>
            <Field label="Target Completion">
              <Input type="date" value={form.targetCompletionDate || ''} onChange={e => set('targetCompletionDate', e.target.value)} />
            </Field>
          </div>
          <Field label="Scope">
            <Input placeholder="e.g. All IT systems and controls" value={form.scope || ''} onChange={e => set('scope', e.target.value)} />
          </Field>
          <Field label="Description">
            <textarea
              className="w-full min-h-[80px] px-3 py-2 rounded-md border border-input bg-background text-sm resize-none"
              placeholder="Brief description of audit objectives..."
              value={form.description || ''}
              onChange={e => set('description', e.target.value)}
            />
          </Field>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>Cancel</Button>
          <Button className="bg-[#003087] hover:bg-[#003087]/90" onClick={handleSubmit} disabled={saving}>
            {saving && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
            Create Audit
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

// ─── 2. Create Workflow ───────────────────────────────────────────────────────

interface CreateWorkflowModalProps {
  open: boolean;
  onClose: () => void;
  onCreated: () => void;
  audits: any[];
}

export function CreateWorkflowModal({ open, onClose, onCreated, audits }: CreateWorkflowModalProps) {
  const [workflowType, setWorkflowType] = useState('full_audit');
  const [auditId, setAuditId] = useState('');
  const [priority, setPriority] = useState('normal');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [done, setDone] = useState(false);
  const [taskId, setTaskId] = useState('');

  const handleSubmit = async () => {
    if (!auditId) { setError('Please select an audit.'); return; }
    setSaving(true);
    setError('');
    try {
      const res = await api.post<{ task_id: string }>('/workflows/run', {
        workflow_type: workflowType,
        audit_id: auditId,
        priority,
      });
      if (res.error) { setError(res.error); return; }
      setTaskId(res.data?.task_id || '');
      setDone(true);
      onCreated();
    } catch (e: any) {
      setError(e.message || 'Failed to start workflow');
    } finally {
      setSaving(false);
    }
  };

  const handleClose = () => {
    setDone(false); setTaskId(''); setError('');
    setWorkflowType('full_audit'); setAuditId(''); setPriority('normal');
    onClose();
  };

  return (
    <Dialog open={open} onOpenChange={handleClose}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle className="text-[#003087]">Create Workflow</DialogTitle>
        </DialogHeader>
        {done ? (
          <div className="py-6 text-center space-y-3">
            <CheckCircle2 className="w-12 h-12 text-[#00A651] mx-auto" />
            <p className="font-semibold text-foreground">Workflow queued successfully</p>
            {taskId && <p className="text-xs text-muted-foreground font-mono">Task ID: {taskId}</p>}
            <p className="text-sm text-muted-foreground">You can track progress in the Workflows tab.</p>
            <Button className="bg-[#003087] hover:bg-[#003087]/90 w-full" onClick={handleClose}>Done</Button>
          </div>
        ) : (
          <>
            <div className="space-y-4 py-2">
              {error && <ErrMsg msg={error} />}
              <Field label="Workflow Type">
                <select className="w-full h-10 px-3 rounded-md border border-input bg-background text-sm" value={workflowType} onChange={e => setWorkflowType(e.target.value)}>
                  <option value="full_audit">Full Audit Pipeline</option>
                  <option value="document_processing">Document Processing</option>
                  <option value="risk_assessment">Risk Assessment</option>
                  <option value="compliance_check">Compliance Check</option>
                  <option value="evidence_analysis">Evidence Analysis</option>
                  <option value="report_generation">Report Generation</option>
                </select>
              </Field>
              <Field label="Audit *">
                <select className="w-full h-10 px-3 rounded-md border border-input bg-background text-sm" value={auditId} onChange={e => setAuditId(e.target.value)}>
                  <option value="">— Select audit —</option>
                  {audits.map((a: any) => (
                    <option key={a.id || a.code} value={a.id || a.code}>
                      {a.auditCode || a.code} — {a.name}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Priority">
                <select className="w-full h-10 px-3 rounded-md border border-input bg-background text-sm" value={priority} onChange={e => setPriority(e.target.value)}>
                  <option value="low">Low</option>
                  <option value="normal">Normal</option>
                  <option value="high">High</option>
                </select>
              </Field>
            </div>
            <DialogFooter>
              <Button variant="outline" onClick={handleClose}>Cancel</Button>
              <Button className="bg-[#003087] hover:bg-[#003087]/90" onClick={handleSubmit} disabled={saving}>
                {saving && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
                Start Workflow
              </Button>
            </DialogFooter>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}

// ─── 3. Generate Report ───────────────────────────────────────────────────────

export interface TemplateSelection {
  id?: string;
  name: string;
  sections: string[];
  reportType?: string;
}

interface GenerateReportModalProps {
  open: boolean;
  onClose: () => void;
  onCreated: () => void;
  audits: any[];
  preselectedAuditId?: string;
  preselectedTemplate?: TemplateSelection;
}

export function GenerateReportModal({ open, onClose, onCreated, audits, preselectedAuditId, preselectedTemplate }: GenerateReportModalProps) {
  const [auditId, setAuditId] = useState(preselectedAuditId || '');
  const [title, setTitle] = useState('');
  const [reportType, setReportType] = useState(preselectedTemplate?.reportType || 'draft');
  const [executiveSummary, setExecutiveSummary] = useState('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [done, setDone] = useState(false);

  // Sync template defaults when modal opens
  useEffect(() => {
    if (open) {
      setAuditId(preselectedAuditId || '');
      setReportType(preselectedTemplate?.reportType || 'draft');
    }
  }, [open, preselectedAuditId, preselectedTemplate]);

  const handleSubmit = async () => {
    if (!auditId) { setError('Please select an audit.'); return; }
    if (!title.trim()) { setError('Report title is required.'); return; }
    setSaving(true);
    setError('');
    try {
      const res = await reportService.createReport({
        auditId,
        title,
        reportType,
        templateId: preselectedTemplate?.id,
        executiveSummary: executiveSummary || undefined,
      });
      if (res.error) { setError(res.error); return; }
      setDone(true);
      onCreated();
    } catch (e: any) {
      setError(e.message || 'Failed to create report');
    } finally {
      setSaving(false);
    }
  };

  const handleClose = () => {
    setDone(false); setError('');
    setAuditId(preselectedAuditId || ''); setTitle('');
    setReportType(preselectedTemplate?.reportType || 'draft');
    setExecutiveSummary('');
    onClose();
  };

  return (
    <Dialog open={open} onOpenChange={handleClose}>
      <DialogContent className="max-w-lg">
        <DialogHeader>
          <DialogTitle className="text-[#003087]">Generate Report</DialogTitle>
        </DialogHeader>
        {done ? (
          <div className="py-6 text-center space-y-3">
            <CheckCircle2 className="w-12 h-12 text-[#00A651] mx-auto" />
            <p className="font-semibold">Report created as draft</p>
            <p className="text-sm text-muted-foreground">Open the Reports tab to add content, submit for approval, or export to PDF/Word.</p>
            <Button className="bg-[#003087] hover:bg-[#003087]/90 w-full" onClick={handleClose}>Done</Button>
          </div>
        ) : (
          <>
            <div className="space-y-4 py-2">
              {error && <ErrMsg msg={error} />}

              {/* Template indicator */}
              {preselectedTemplate && (
                <div className="flex items-center gap-2 px-3 py-2 bg-[#003087]/5 border border-[#003087]/20 rounded-md">
                  <Settings className="w-4 h-4 text-[#003087] flex-shrink-0" />
                  <div className="flex-1 min-w-0">
                    <p className="text-xs font-medium text-[#003087]">Using template: {preselectedTemplate.name}</p>
                    <p className="text-xs text-muted-foreground">{preselectedTemplate.sections.length} sections pre-configured</p>
                  </div>
                  <Badge className="text-[10px] bg-[#003087] flex-shrink-0">
                    {preselectedTemplate.sections.length} sections
                  </Badge>
                </div>
              )}

              <Field label="Audit *">
                <select className="w-full h-10 px-3 rounded-md border border-input bg-background text-sm" value={auditId} onChange={e => setAuditId(e.target.value)}>
                  <option value="">— Select audit —</option>
                  {audits.map((a: any) => (
                    <option key={a.id || a.code} value={a.id || a.code}>
                      {a.auditCode || a.code} — {a.name}
                    </option>
                  ))}
                </select>
              </Field>
              <div className="grid grid-cols-2 gap-4">
                <Field label="Report Title *">
                  <Input placeholder="Q2 IT Audit Report" value={title} onChange={e => setTitle(e.target.value)} />
                </Field>
                <Field label="Type">
                  <select className="w-full h-10 px-3 rounded-md border border-input bg-background text-sm" value={reportType} onChange={e => setReportType(e.target.value)}>
                    <option value="draft">Draft</option>
                    <option value="interim">Interim</option>
                    <option value="final">Final</option>
                    <option value="summary">Summary</option>
                  </select>
                </Field>
              </div>
              <Field label="Executive Summary (optional)">
                <textarea
                  className="w-full min-h-[100px] px-3 py-2 rounded-md border border-input bg-background text-sm resize-none"
                  placeholder="Brief overview of key findings and conclusions..."
                  value={executiveSummary}
                  onChange={e => setExecutiveSummary(e.target.value)}
                />
              </Field>

              {/* Section preview from template */}
              {preselectedTemplate && preselectedTemplate.sections.length > 0 && (
                <div className="bg-gray-50 rounded-md p-3 space-y-1.5">
                  <p className="text-xs font-medium text-muted-foreground mb-2">Sections that will be created:</p>
                  {preselectedTemplate.sections.map((sec, i) => (
                    <div key={i} className="flex items-center gap-2">
                      <div className="w-1.5 h-1.5 rounded-full bg-[#003087] flex-shrink-0" />
                      <span className="text-xs text-foreground">{sec}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
            <DialogFooter>
              <Button variant="outline" onClick={handleClose}>Cancel</Button>
              <Button className="bg-[#003087] hover:bg-[#003087]/90" onClick={handleSubmit} disabled={saving}>
                {saving && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
                Create Report
              </Button>
            </DialogFooter>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}

// ─── 4. Add User ──────────────────────────────────────────────────────────────

interface AddUserModalProps {
  open: boolean;
  onClose: () => void;
  onCreated: () => void;
}

export function AddUserModal({ open, onClose, onCreated }: AddUserModalProps) {
  const [form, setForm] = useState<Partial<CreateUserRequest>>({ role: 'auditor', isActive: true });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [done, setDone] = useState(false);

  const set = (k: keyof CreateUserRequest, v: any) => setForm(f => ({ ...f, [k]: v }));

  const handleSubmit = async () => {
    if (!form.username?.trim() || !form.email?.trim() || !form.password?.trim() || !form.firstName?.trim() || !form.lastName?.trim()) {
      setError('All fields except Department are required.');
      return;
    }
    setSaving(true);
    setError('');
    try {
      const res = await userService.createUser(form as CreateUserRequest);
      if (res.error) { setError(res.error); return; }
      setDone(true);
      onCreated();
    } catch (e: any) {
      setError(e.message || 'Failed to create user');
    } finally {
      setSaving(false);
    }
  };

  const handleClose = () => {
    setDone(false); setError('');
    setForm({ role: 'auditor', isActive: true });
    onClose();
  };

  return (
    <Dialog open={open} onOpenChange={handleClose}>
      <DialogContent className="max-w-lg max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="text-[#003087]">Add User</DialogTitle>
        </DialogHeader>
        {done ? (
          <div className="py-6 text-center space-y-3">
            <CheckCircle2 className="w-12 h-12 text-[#00A651] mx-auto" />
            <p className="font-semibold">User created successfully</p>
            <p className="text-sm text-muted-foreground">They can now log in with their Ecobank credentials.</p>
            <Button className="bg-[#003087] hover:bg-[#003087]/90 w-full" onClick={handleClose}>Done</Button>
          </div>
        ) : (
          <>
            <div className="space-y-4 py-2">
              {error && <ErrMsg msg={error} />}
              <div className="grid grid-cols-2 gap-4">
                <Field label="First Name *">
                  <Input value={form.firstName || ''} onChange={e => set('firstName', e.target.value)} />
                </Field>
                <Field label="Last Name *">
                  <Input value={form.lastName || ''} onChange={e => set('lastName', e.target.value)} />
                </Field>
              </div>
              <Field label="Username *">
                <Input placeholder="firstname.lastname" value={form.username || ''} onChange={e => set('username', e.target.value)} />
              </Field>
              <Field label="Email *">
                <Input type="email" placeholder="user@ecobank.com" value={form.email || ''} onChange={e => set('email', e.target.value)} />
              </Field>
              <Field label="Temporary Password *">
                <Input type="password" placeholder="Min 8 characters" value={form.password || ''} onChange={e => set('password', e.target.value)} />
              </Field>
              <div className="grid grid-cols-2 gap-4">
                <Field label="Role *">
                  <select className="w-full h-10 px-3 rounded-md border border-input bg-background text-sm" value={form.role} onChange={e => set('role', e.target.value as UserRole)}>
                    <option value={UserRole.AUDITOR}>Auditor</option>
                    <option value={UserRole.AUDIT_HEAD}>Audit Head</option>
                    <option value={UserRole.SUPER_ADMIN}>Super Admin</option>
                  </select>
                </Field>
                <Field label="Department">
                  <Input placeholder="Internal Audit" value={form.department || ''} onChange={e => set('department', e.target.value)} />
                </Field>
              </div>
            </div>
            <DialogFooter>
              <Button variant="outline" onClick={handleClose}>Cancel</Button>
              <Button className="bg-[#003087] hover:bg-[#003087]/90" onClick={handleSubmit} disabled={saving}>
                {saving && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
                Create User
              </Button>
            </DialogFooter>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}

// ─── 5. Edit User ─────────────────────────────────────────────────────────────

interface EditUserModalProps {
  open: boolean;
  onClose: () => void;
  onSaved: () => void;
  userData: any;
}

export function EditUserModal({ open, onClose, onSaved, userData }: EditUserModalProps) {
  const [form, setForm] = useState({
    firstName: userData?.firstName || userData?.first_name || '',
    lastName: userData?.lastName || userData?.last_name || '',
    email: userData?.email || '',
    role: userData?.role || 'auditor',
    department: userData?.department || '',
    isActive: userData?.isActive ?? userData?.is_active ?? true,
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const set = (k: string, v: any) => setForm(f => ({ ...f, [k]: v }));

  const handleSubmit = async () => {
    setSaving(true);
    setError('');
    try {
      const res = await userService.updateUser(userData.id, {
        firstName: form.firstName,
        lastName: form.lastName,
        email: form.email,
        role: form.role as UserRole,
        department: form.department,
        isActive: form.isActive,
      });
      if (res.error) { setError(res.error); return; }
      onSaved();
      onClose();
    } catch (e: any) {
      setError(e.message || 'Failed to update user');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onClose}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle className="text-[#003087]">Edit User</DialogTitle>
        </DialogHeader>
        <div className="space-y-4 py-2">
          {error && <ErrMsg msg={error} />}
          <div className="grid grid-cols-2 gap-4">
            <Field label="First Name">
              <Input value={form.firstName} onChange={e => set('firstName', e.target.value)} />
            </Field>
            <Field label="Last Name">
              <Input value={form.lastName} onChange={e => set('lastName', e.target.value)} />
            </Field>
          </div>
          <Field label="Email">
            <Input type="email" value={form.email} onChange={e => set('email', e.target.value)} />
          </Field>
          <div className="grid grid-cols-2 gap-4">
            <Field label="Role">
              <select className="w-full h-10 px-3 rounded-md border border-input bg-background text-sm" value={form.role} onChange={e => set('role', e.target.value as UserRole)}>
                <option value={UserRole.AUDITOR}>Auditor</option>
                <option value={UserRole.AUDIT_HEAD}>Audit Head</option>
                <option value={UserRole.SUPER_ADMIN}>Super Admin</option>
              </select>
            </Field>
            <Field label="Department">
              <Input value={form.department} onChange={e => set('department', e.target.value)} />
            </Field>
          </div>
          <div className="flex items-center gap-3">
            <input type="checkbox" id="isActive" checked={form.isActive} onChange={e => set('isActive', e.target.checked)} className="w-4 h-4" />
            <label htmlFor="isActive" className="text-sm font-medium">Active account</label>
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>Cancel</Button>
          <Button className="bg-[#003087] hover:bg-[#003087]/90" onClick={handleSubmit} disabled={saving}>
            {saving && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
            Save Changes
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

// ─── 6. Update Audit ──────────────────────────────────────────────────────────

interface UpdateAuditModalProps {
  open: boolean;
  onClose: () => void;
  onUpdated: () => void;
  audit: any;
}

export function UpdateAuditModal({ open, onClose, onUpdated, audit }: UpdateAuditModalProps) {
  const [form, setForm] = useState<any>({});
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState(false);

  useEffect(() => {
    if (audit) {
      setForm({
        status: audit.status || 'planning',
        progress: audit.progress ?? 0,
        phase: audit.phase || '',
        riskLevel: audit.riskLevel || audit.risk_level || 'medium',
        description: audit.description || '',
      });
      setError('');
      setSuccess(false);
    }
  }, [audit]);

  const set = (k: string, v: any) => setForm((f: any) => ({ ...f, [k]: v }));

  const handleSubmit = async () => {
    setSaving(true);
    setError('');
    try {
      const id = audit.id || audit.auditId;
      const res = await auditService.updateAudit(id, {
        status: form.status,
        progress: Number(form.progress),
        phase: form.phase,
        riskLevel: form.riskLevel,
        description: form.description,
      } as any);
      if (res.error) { setError(res.error); return; }
      setSuccess(true);
      setTimeout(() => { onUpdated(); onClose(); }, 800);
    } catch (e: any) {
      setError(e.message || 'Failed to update audit');
    } finally {
      setSaving(false);
    }
  };

  if (!audit) return null;

  return (
    <Dialog open={open} onOpenChange={onClose}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle className="text-[#003087]">Update Audit</DialogTitle>
          <p className="text-xs text-muted-foreground">{audit.auditCode || audit.code} — {audit.name}</p>
        </DialogHeader>
        <div className="space-y-4 py-2">
          {error && <ErrMsg msg={error} />}
          {success && (
            <div className="flex items-center gap-2 p-3 bg-green-50 border border-green-200 rounded-lg text-sm text-green-700">
              <CheckCircle2 className="w-4 h-4" /> Audit updated successfully
            </div>
          )}

          <div className="grid grid-cols-2 gap-4">
            <Field label="Status">
              <select className="w-full h-10 px-3 rounded-md border border-input bg-background text-sm" value={form.status} onChange={e => set('status', e.target.value)}>
                <option value="planning">Planning</option>
                <option value="fieldwork">Fieldwork</option>
                <option value="reporting">Reporting</option>
                <option value="completed">Completed</option>
              </select>
            </Field>
            <Field label="Phase">
              <Input placeholder="e.g. Kick-off" value={form.phase} onChange={e => set('phase', e.target.value)} />
            </Field>
          </div>

          <Field label={`Progress — ${form.progress}%`}>
            <input
              type="range" min={0} max={100} step={5}
              value={form.progress}
              onChange={e => set('progress', e.target.value)}
              className="w-full accent-[#003087]"
            />
            <div className="flex justify-between text-xs text-muted-foreground mt-0.5">
              <span>0%</span><span>50%</span><span>100%</span>
            </div>
          </Field>

          <Field label="Risk Level">
            <select className="w-full h-10 px-3 rounded-md border border-input bg-background text-sm" value={form.riskLevel} onChange={e => set('riskLevel', e.target.value)}>
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
              <option value="critical">Critical</option>
            </select>
          </Field>

          <Field label="Notes / Description">
            <textarea
              className="w-full px-3 py-2 rounded-md border border-input bg-background text-sm min-h-[80px] resize-none"
              placeholder="Add update notes…"
              value={form.description}
              onChange={e => set('description', e.target.value)}
            />
          </Field>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose} disabled={saving}>Cancel</Button>
          <Button className="bg-[#003087] hover:bg-[#003087]/90" onClick={handleSubmit} disabled={saving || success}>
            {saving && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
            Save Changes
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

// ─── 7. View Audit ────────────────────────────────────────────────────────────

interface ViewAuditModalProps {
  open: boolean;
  onClose: () => void;
  audit: any;
}

export function ViewAuditModal({ open, onClose, audit }: ViewAuditModalProps) {
  if (!audit) return null;

  const rows = [
    ['Audit Code', audit.auditCode || audit.code],
    ['Type', (audit.auditType || audit.type || '').replace(/_/g, ' ')],
    ['Status', audit.status],
    ['Phase', audit.phase || '—'],
    ['Risk Level', audit.riskLevel || audit.risk || '—'],
    ['Department', audit.department || '—'],
    ['Progress', `${audit.progress ?? 0}%`],
    ['Start Date', audit.startDate || audit.start || '—'],
    ['Target Completion', audit.targetCompletionDate || audit.deadline || '—'],
    ['Findings', audit.findingsCount ?? audit.findings ?? 0],
    ['Description', audit.description || '—'],
    ['Scope', audit.scope || '—'],
  ];

  return (
    <Dialog open={open} onOpenChange={onClose}>
      <DialogContent className="max-w-lg max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="text-[#003087]">{audit.name}</DialogTitle>
        </DialogHeader>
        <div className="space-y-2 py-2">
          {rows.map(([label, value]) => (
            <div key={label} className="flex gap-3 py-2 border-b border-gray-100 last:border-0">
              <span className="text-sm font-medium text-[#003087] w-40 flex-shrink-0">{label}</span>
              <span className="text-sm text-foreground capitalize">{String(value)}</span>
            </div>
          ))}
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>Close</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

// ─── 7. Configure Agent ───────────────────────────────────────────────────────

interface ConfigureAgentModalProps {
  open: boolean;
  onClose: () => void;
  agent: any;
}

export function ConfigureAgentModal({ open, onClose, agent }: ConfigureAgentModalProps) {
  const [priority, setPriority] = useState(agent?.priority || 'normal');
  const [maxTasks, setMaxTasks] = useState(String(agent?.maxConcurrentTasks || 3));
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState('');

  // Load persisted config when the modal opens
  useEffect(() => {
    if (!open || !agent?.id) return;
    api.get<{ priority: string; maxConcurrentTasks: number }>(`/system/agents/${agent.id}/config`)
      .then(res => {
        if (res.data) {
          setPriority(res.data.priority);
          setMaxTasks(String(res.data.maxConcurrentTasks));
        }
      })
      .catch(() => {}); // non-fatal — fall back to props
  }, [open, agent?.id]);

  const handleSave = async () => {
    setError('');
    setSaving(true);
    try {
      await api.post(`/system/agents/${agent?.id}/configure`, {
        priority,
        maxConcurrentTasks: parseInt(maxTasks, 10),
      });
      setSaved(true);
      setTimeout(() => { setSaved(false); onClose(); }, 1200);
    } catch (err: any) {
      setError(err?.response?.data?.error || 'Failed to save configuration');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onClose}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle className="text-[#003087] flex items-center gap-2">
            <Settings className="w-5 h-5" />
            Configure: {agent?.name || 'Agent'}
          </DialogTitle>
        </DialogHeader>
        {saved ? (
          <div className="py-6 text-center">
            <CheckCircle2 className="w-10 h-10 text-[#00A651] mx-auto mb-2" />
            <p className="text-sm font-medium">Configuration saved</p>
          </div>
        ) : (
          <>
            <div className="space-y-4 py-2">
              <div className="p-3 bg-blue-50 rounded-lg text-xs text-[#003087]">
                Current status: <Badge className="bg-[#00A651] text-white ml-1">{agent?.status || 'active'}</Badge>
                {agent?.currentTask && <span className="ml-2 text-muted-foreground">Task: {agent.currentTask}</span>}
              </div>
              {error && <ErrMsg msg={error} />}
              <Field label="Execution Priority">
                <select className="w-full h-10 px-3 rounded-md border border-input bg-background text-sm" value={priority} onChange={e => setPriority(e.target.value)}>
                  <option value="low">Low — run when idle</option>
                  <option value="normal">Normal — standard scheduling</option>
                  <option value="high">High — prioritise over others</option>
                </select>
              </Field>
              <Field label="Max Concurrent Tasks">
                <Input type="number" min={1} max={10} value={maxTasks} onChange={e => setMaxTasks(e.target.value)} />
              </Field>
              {agent?.taskTypes && (
                <div>
                  <Label className="text-sm font-medium text-gray-700">Assigned Task Types</Label>
                  <div className="flex flex-wrap gap-2 mt-2">
                    {agent.taskTypes.map((t: string) => (
                      <Badge key={t} variant="outline" className="border-[#003087] text-[#003087]">{t}</Badge>
                    ))}
                  </div>
                </div>
              )}
            </div>
            <DialogFooter>
              <Button variant="outline" onClick={onClose}>Cancel</Button>
              <Button className="bg-[#003087] hover:bg-[#003087]/90" onClick={handleSave} disabled={saving}>
                {saving && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
                Save Config
              </Button>
            </DialogFooter>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}

// ─── 8. Configure LLM Model ───────────────────────────────────────────────────

interface ConfigureModelModalProps {
  open: boolean;
  onClose: () => void;
  model: any;
}

export function ConfigureModelModal({ open, onClose, model }: ConfigureModelModalProps) {
  const [temp, setTemp] = useState('0.7');
  const [topP, setTopP] = useState('0.9');
  const [maxTokens, setMaxTokens] = useState('4096');
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState('');

  // Derive a safe URL slug from the model name (e.g. "qwen2.5:7b" → "qwen2.5:7b")
  const modelSlug = model?.name ? encodeURIComponent(model.name) : null;

  // Load persisted config when the modal opens
  useEffect(() => {
    if (!open || !modelSlug) return;
    api.get<{ temperature: number; topP: number; maxTokens: number }>(`/system/models/${modelSlug}/config`)
      .then(res => {
        if (res.data) {
          setTemp(String(res.data.temperature));
          setTopP(String(res.data.topP));
          setMaxTokens(String(res.data.maxTokens));
        }
      })
      .catch(() => {}); // non-fatal
  }, [open, modelSlug]);

  const handleSave = async () => {
    setError('');
    setSaving(true);
    try {
      await api.post(`/system/models/${modelSlug}/configure`, {
        temperature: parseFloat(temp),
        topP: parseFloat(topP),
        maxTokens: parseInt(maxTokens, 10),
      });
      setSaved(true);
      setTimeout(() => { setSaved(false); onClose(); }, 1200);
    } catch (err: any) {
      setError(err?.response?.data?.error || 'Failed to save configuration');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onClose}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle className="text-[#003087] flex items-center gap-2">
            <Cpu className="w-5 h-5" />
            Configure: {model?.name || 'Model'}
          </DialogTitle>
        </DialogHeader>
        {saved ? (
          <div className="py-6 text-center">
            <CheckCircle2 className="w-10 h-10 text-[#00A651] mx-auto mb-2" />
            <p className="text-sm font-medium">Model configuration saved</p>
          </div>
        ) : (
          <>
            <div className="space-y-4 py-2">
              <div className="p-3 bg-gray-50 rounded-lg text-xs space-y-1">
                <div className="flex justify-between"><span className="text-muted-foreground">Version</span><span className="font-medium">{model?.version || 'N/A'}</span></div>
                <div className="flex justify-between"><span className="text-muted-foreground">Size</span><span className="font-medium">{model?.size || 'N/A'}</span></div>
                <div className="flex justify-between"><span className="text-muted-foreground">Status</span><Badge className="bg-[#00A651] text-white text-xs">{model?.status || 'running'}</Badge></div>
              </div>
              {error && <ErrMsg msg={error} />}
              <Field label="Temperature (0 – 1)">
                <Input type="number" min={0} max={1} step={0.1} value={temp} onChange={e => setTemp(e.target.value)} />
              </Field>
              <Field label="Top-P (0 – 1)">
                <Input type="number" min={0} max={1} step={0.05} value={topP} onChange={e => setTopP(e.target.value)} />
              </Field>
              <Field label="Max Output Tokens">
                <Input type="number" min={256} max={32768} step={256} value={maxTokens} onChange={e => setMaxTokens(e.target.value)} />
              </Field>
            </div>
            <DialogFooter>
              <Button variant="outline" onClick={onClose}>Cancel</Button>
              <Button className="bg-[#003087] hover:bg-[#003087]/90" onClick={handleSave} disabled={saving}>
                {saving && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
                Save Config
              </Button>
            </DialogFooter>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}
