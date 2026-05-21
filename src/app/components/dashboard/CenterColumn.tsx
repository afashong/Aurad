import {
    Activity,
    AlertCircle,
    AlertTriangle,
    ArrowRightLeft,
    CheckCircle2,
    CircleDot,
    Clock,
    Cpu,
    Download,
    Eye,
    FileCheck,
    FileDown,
    FileText,
    FileType,
    Filter,
    FolderOpen,
    Gauge,
    ListChecks,
    Loader,
    MessageSquare,
    Network,
    PauseCircle,
    PlayCircle,
    Plug,
    Plus,
    Search,
    Settings,
    ShieldAlert,
    Sparkles,
    Sun,
    Target,
    ThumbsDown,
    ThumbsUp,
    Timer,
    TrendingDown,
    TrendingUp,
    Upload,
    UserCheck,
    UserPlus,
    Workflow,
    Zap
} from 'lucide-react';
import { useEffect, useState } from 'react';
import { Cell, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { aiService, api, auditService, reportService, userService } from '../../../services';
import type { Audit } from '../../../services/audit.service';
import type { Report } from '../../../services/report.service';
import type { User } from '../../../types/auth';
import { UserRole } from '../../../types/auth';
import { Avatar, AvatarFallback } from '../ui/avatar';
import { Badge } from '../ui/badge';
import { Button } from '../ui/button';
import { Card } from '../ui/card';
import { ARatAuditPlan } from './ARatAuditPlan';
import {
    AddUserModal,
    ConfigureAgentModal, ConfigureModelModal,
    CreateWorkflowModal,
    EditUserModal,
    GenerateReportModal,
    NewAuditModal,
    UpdateAuditModal,
    ViewAuditModal,
} from './ActionModals';
import { AdermReconciliation } from './AdermReconciliation';
import { AuditComparison } from './AuditComparison';
import { AuditInsightsDialog } from './AuditInsightsDialog';
import { AuditTimeline } from './AuditTimeline';
import { BestPractices } from './BestPractices';
import { ComplianceScore } from './ComplianceScore';
import { DocsAndFaq } from './DocsAndFaq';
import { DocumentReview } from './DocumentReview';
import { DocumentUploadModal } from './DocumentUploadModal';
import { DraftFindingsGenerator } from './DraftFindingsGenerator';
import { EvidenceVault } from './EvidenceVault';
import { FindingsTracker } from './FindingsTracker';
import { FormaModule } from './FormaModule';
import { NaturalLanguageSearch } from './NaturalLanguageSearch';
import { PolicyLibrary } from './PolicyLibrary';
import { ReportTemplates } from './ReportTemplates';
import { RiskHeatmap } from './RiskHeatmap';
import { TwoFactorSettings } from './TwoFactorSettings';
import { WorkflowGuide } from './WorkflowGuide';

interface CenterColumnProps {
  userData: any;
  user: User | null;
  activeNav: string;
  setActiveNav: (nav: string) => void;
}

export function CenterColumn({ userData, user, activeNav, setActiveNav }: CenterColumnProps) {
  const [selectedAuditTab, setSelectedAuditTab] = useState<'general' | 'hr' | 'finance'>('general');
  const [findingsSubTab, setFindingsSubTab] = useState<'tracker' | 'draft'>('tracker');
  const [isUploadModalOpen, setIsUploadModalOpen] = useState(false);

  // System tab live data
  const [systemUserList, setSystemUserList] = useState<User[]>([]);
  const [systemAuditTrailData, setSystemAuditTrailData] = useState<any[]>([]);
  const [infraHealth, setInfraHealth] = useState<{ docker: any; postgres: any; vectordb: any } | null>(null);
  const [systemStats, setSystemStats] = useState<any>(null);

  // Agents tab live data
  const [liveAgents, setLiveAgents] = useState<any[]>([]);

  // Documents tab live data
  const [docCollections, setDocCollections] = useState<any[]>([]);
  const [aratConnection, setAratConnection] = useState<any>(null);

  // Action modal state
  const [newAuditOpen, setNewAuditOpen] = useState(false);
  const [createWorkflowOpen, setCreateWorkflowOpen] = useState(false);
  const [generateReportOpen, setGenerateReportOpen] = useState(false);
  const [generateReportAuditId, setGenerateReportAuditId] = useState<string | undefined>();
  const [generateReportTemplate, setGenerateReportTemplate] = useState<{ id?: string; name: string; sections: string[]; reportType?: string } | undefined>();
  const [addUserOpen, setAddUserOpen] = useState(false);
  const [editUserData, setEditUserData] = useState<User | null>(null);
  const [viewAuditData, setViewAuditData] = useState<Audit | null>(null);
  const [updateAuditData, setUpdateAuditData] = useState<Audit | null>(null);
  const [configureAgentData, setConfigureAgentData] = useState<{ id?: string; name: string; status?: string; priority?: string; maxConcurrentTasks?: number } | null>(null);
  const [configureModelData, setConfigureModelData] = useState<{ id: string; name: string } | null>(null);

  // Audit insights dialog
  const [insightsAudit, setInsightsAudit] = useState<Audit | null>(null);

  // Comment inline form state
  const [commentTargetCode, setCommentTargetCode] = useState<string | null>(null);
  const [commentText, setCommentText] = useState('');
  const [commentSending, setCommentSending] = useState(false);

  // Report gallery filter
  const [reportFilter, setReportFilter] = useState('all');

  // State for API data
  const [activeAudits, setActiveAudits] = useState<Audit[]>([]);
  const [hrAudits, setHrAudits] = useState<Audit[]>([]);
  const [financeAudits, setFinanceAudits] = useState<Audit[]>([]);
  const [pendingApprovals, setPendingApprovals] = useState<Report[]>([]);
  const [reportsList, setReportsList] = useState<Report[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exportingId, setExportingId] = useState<string | null>(null);

  // Role-based permissions
  const canApprove = user && user.role === UserRole.AUDIT_HEAD; // Only Audit Head can approve audits
  const canAssignAudits = user && user.role === UserRole.AUDIT_HEAD; // Only Audit Head can assign audits
  const canAccessRestricted = user && (user.role === UserRole.AUDIT_HEAD || user.role === UserRole.SUPER_ADMIN); // View HR/Finance audits
  const canConfigureWorkflows = user && user.role === UserRole.SUPER_ADMIN; // Only Super Admin can create workflows
  const canConfigureAgents = user && user.role === UserRole.SUPER_ADMIN; // Only Super Admin can configure agents
  const isAuditor = user && user.role === UserRole.AUDITOR;

  const getGreeting = () => {
    const hour = new Date().getHours();
    if (hour < 12) return 'Good morning';
    if (hour < 18) return 'Good afternoon';
    return 'Good evening';
  };

  // Handle document upload
  const handleDocumentUpload = async (file: File, category: string, workflow: string) => {
    const result = await api.uploadFile('/chat/upload', file, { category, workflow });
    if (result.error) throw new Error(result.error);
    return result.data;
  };

  // Fetch data from backend
  useEffect(() => {
    const fetchData = async () => {
      if (!user) return;

      setIsLoading(true);
      setError(null);

      try {
        // Fetch audits based on role
        if (isAuditor) {
          const response = await auditService.getMyAudits();
          if (response.error) throw new Error(response.error);
          setActiveAudits(response.data?.audits || []);
        } else {
          const response = await auditService.getAudits();
          if (response.error) throw new Error(response.error);
          setActiveAudits(response.data?.audits || []);
        }

        // Fetch restricted audits for Audit Head and Super Admin
        if (canAccessRestricted) {
          const [hrResponse, financeResponse, approvalsResponse] = await Promise.all([
            auditService.getHRAudits(),
            auditService.getFinanceAudits(),
            reportService.getPendingApprovals(),
          ]);

          if (hrResponse.error) throw new Error(hrResponse.error);
          if (financeResponse.error) throw new Error(financeResponse.error);
          if (approvalsResponse.error) throw new Error(approvalsResponse.error);

          setHrAudits(hrResponse.data?.audits || []);
          setFinanceAudits(financeResponse.data?.audits || []);
          setPendingApprovals(approvalsResponse.data?.reports || []);
        }

        // Fetch reports for reports tab (all roles)
        const reportsRes = await reportService.getReports({ limit: 50 });
        if (reportsRes.error) throw new Error(reportsRes.error);
        setReportsList(reportsRes.data?.reports || []);

        // Super admin: fetch users, audit trail, stats, and infrastructure health in parallel
        if (user?.role === UserRole.SUPER_ADMIN) {
          const [usersRes, logsRes, statsRes, dockerRes, pgRes, vdbRes] = await Promise.all([
            userService.getUsers({ limit: 50 }),
            api.get<{ logs: any[] }>('/system/audit-logs', { limit: 20 }),
            api.get<any>('/system/statistics'),
            api.get<any>('/system/infrastructure/docker'),
            api.get<any>('/system/infrastructure/postgres'),
            api.get<any>('/system/infrastructure/vectordb'),
          ]);
          if (usersRes.data) setSystemUserList(usersRes.data.users || []);
          if (logsRes.data) setSystemAuditTrailData(logsRes.data.logs || []);
          if (statsRes.data) setSystemStats(statsRes.data);
          setInfraHealth({
            docker: dockerRes.data || null,
            postgres: pgRes.data || null,
            vectordb: vdbRes.data || null,
          });
        }
      } catch (err: any) {
        console.error('Error fetching dashboard data:', err);
        setError(err.message || 'Failed to load dashboard data');
      } finally {
        setIsLoading(false);
      }
    };

    fetchData();
  }, [user, isAuditor, canAccessRestricted]);

  const displayActiveAudits = activeAudits;
  const displayHrAudits = hrAudits;
  const displayFinanceAudits = financeAudits;
  const displayPendingApprovals = pendingApprovals;

  const handleExportReport = async (reportId: string, format: 'pdf' | 'docx') => {
    setExportingId(reportId);
    try {
      await reportService.exportReport(reportId, format);
    } catch (e: any) {
      alert('Export failed: ' + (e.message || 'Unknown error'));
    } finally {
      setExportingId(null);
    }
  };

  const handleGenerateReport = (auditCode: string, _auditName: string) => {
    const audit = activeAudits.find((a: any) => (a.auditCode || a.code) === auditCode);
    setGenerateReportAuditId(audit?.id || auditCode);
    setGenerateReportOpen(true);
  };

  const handleApproval = async (reportId: string, action: 'approve' | 'reject') => {
    try {
      if (action === 'approve') {
        const response = await reportService.approveReport(reportId);
        if (response.data) {
          alert('Report approved successfully');
          // Refresh pending approvals
          const approvalsResponse = await reportService.getPendingApprovals();
          if (approvalsResponse.data) {
            setPendingApprovals(approvalsResponse.data.reports || []);
          }
        }
      } else {
        const reason = prompt('Please provide a reason for rejection:');
        if (reason) {
          const response = await reportService.rejectReport(reportId, reason);
          if (response.data) {
            alert('Report rejected successfully');
            // Refresh pending approvals
            const approvalsResponse = await reportService.getPendingApprovals();
            if (approvalsResponse.data) {
              setPendingApprovals(approvalsResponse.data.reports || []);
            }
          }
        }
      }
    } catch (error: any) {
      console.error('Error processing approval:', error);
      alert('Failed to process approval: ' + error.message);
    }
  };

  // Super Admin: LLM Models — fetched live from Ollama via backend
  const [systemLLMModels, setSystemLLMModels] = useState<any[]>([]);
  const [ollamaStatus, setOllamaStatus] = useState<'loading' | 'healthy' | 'offline'>('loading');

  // AI Insights and Agent Logs
  const [aiInsights, setAiInsights] = useState<any[]>([]);
  const [agentLogs, setAgentLogs] = useState<any[]>([]);
  const [reportTemplates, setReportTemplates] = useState<any[]>([]);

  // Super Admin: Infrastructure Health — derived from live API data
  const infrastructureHealth = [
    {
      name: 'Ollama Models',
      status: ollamaStatus === 'healthy' ? 'healthy' : ollamaStatus === 'loading' ? 'loading' : 'offline',
      uptime: '—',
      details: systemLLMModels.length > 0
        ? { models_loaded: systemLLMModels.filter((m: any) => m.status === 'loaded').length, models_total: systemLLMModels.length }
        : { status: ollamaStatus },
      cpu: 0, memory: 0, icon: Cpu,
      color: ollamaStatus === 'healthy' ? '#00A651' : '#E31E24',
    },
    {
      name: 'Docker Containers',
      status: infraHealth?.docker?.status || 'loading',
      uptime: '—',
      details: infraHealth?.docker?.containers
        ? { running: infraHealth.docker.containers.healthy, total: infraHealth.docker.containers.total }
        : { status: 'fetching…' },
      cpu: 0, memory: 0, icon: Activity,
      color: infraHealth?.docker?.status === 'healthy' ? '#003087' : '#6C757D',
    },
    {
      name: 'PostgreSQL',
      status: infraHealth?.postgres?.status || 'loading',
      uptime: '—',
      details: infraHealth?.postgres
        ? { connections: infraHealth.postgres.connections ?? '—', size: infraHealth.postgres.size || '—', version: infraHealth.postgres.version || '—' }
        : { status: 'fetching…' },
      cpu: 0, memory: 0, icon: FileType,
      color: infraHealth?.postgres?.status === 'healthy' ? '#D4AF37' : '#6C757D',
    },
    {
      name: 'Vector DB',
      status: infraHealth?.vectordb?.status || 'loading',
      uptime: '—',
      details: infraHealth?.vectordb
        ? { embeddings: infraHealth.vectordb.embeddings || '—', collections: infraHealth.vectordb.collections ?? '—' }
        : { status: 'fetching…' },
      cpu: 0, memory: 0, icon: Network,
      color: infraHealth?.vectordb?.status === 'healthy' ? '#00A651' : '#6C757D',
    },
  ];


  useEffect(() => {
    if (activeNav !== 'agents') return;
    aiService.getAgentStatuses()
      .then(res => { if (res.agents) setLiveAgents(res.agents); })
      .catch(() => {});
  }, [activeNav]);

  useEffect(() => {
    if (activeNav !== 'documents') return;
    api.get<{ collections: any[] }>('/chat/collections')
      .then(res => { if (res.data?.collections) setDocCollections(res.data.collections); })
      .catch(() => {});
    api.get<any>('/integrations/arat/connection')
      .then(res => { if (res.data) setAratConnection(res.data); })
      .catch(() => {});
  }, [activeNav]);

  useEffect(() => {
    if (activeNav !== 'system' && activeNav !== 'agents') return;
    api.get<{ status: string; models: any[] }>('/system/infrastructure/ollama').then(res => {
      if (res.data) {
        setOllamaStatus(res.data.status === 'healthy' ? 'healthy' : 'offline');
        setSystemLLMModels(res.data.models || []);
      } else {
        setOllamaStatus('offline');
      }
    }).catch(() => setOllamaStatus('offline'));
  }, [activeNav]);

  // Super Admin: System Audit Trail — mapped from live API data
  const systemAuditTrail = systemAuditTrailData.map((log: any) => ({
    timestamp: log.timestamp ? new Date(log.timestamp).toLocaleString() : '—',
    user: log.username || log.userId || '—',
    action: log.action || '—',
    resource: log.resourceId ? `${log.resourceType}/${log.resourceId}` : (log.resourceType || '—'),
    ipAddress: log.ipAddress || '—',
    status: log.success ? 'success' : 'denied',
  }));

  const kpiData = (() => {
    const completed = activeAudits.filter((a: any) => (a.status || '').toLowerCase() === 'completed').length;
    const highRisk = activeAudits.filter((a: any) => ['high', 'critical'].includes(((a.risk_level || a.riskLevel || '') as string).toLowerCase())).length;
    return [
      { label: 'Total Audits',    value: String(activeAudits.length), change: '', trend: 'up' as const, color: '#00A651' },
      { label: 'Completed',       value: String(completed),           change: '', trend: 'up' as const, color: '#003087' },
      { label: 'Pending Reports', value: String(pendingApprovals.length), change: '', trend: 'up' as const, color: '#D4AF37' },
      { label: 'High Risk',       value: String(highRisk),            change: '', trend: 'up' as const, color: '#E31E24' },
    ];
  })();

  const trendData = (() => {
    const MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
    const counts: Record<string, number> = {};
    activeAudits.forEach((a: any) => {
      const raw = a.created_at || a.createdAt;
      if (raw) {
        const key = MONTHS[new Date(raw).getMonth()];
        counts[key] = (counts[key] || 0) + 1;
      }
    });
    const now = new Date();
    return Array.from({ length: 6 }, (_, i) => {
      const d = new Date(now.getFullYear(), now.getMonth() - 5 + i, 1);
      const key = MONTHS[d.getMonth()];
      return { month: key, audits: counts[key] || 0 };
    });
  })();

  const riskData = (() => {
    const counts: Record<string, number> = { critical: 0, high: 0, medium: 0, low: 0 };
    activeAudits.forEach((a: any) => {
      const r = ((a.risk_level || a.riskLevel || '') as string).toLowerCase();
      if (r in counts) counts[r]++;
    });
    return [
      { name: 'Critical', value: counts.critical, color: '#7C3AED' },
      { name: 'High',     value: counts.high,     color: '#E31E24' },
      { name: 'Medium',   value: counts.medium,   color: '#D4AF37' },
      { name: 'Low',      value: counts.low,      color: '#00A651' },
    ].filter(d => d.value > 0);
  })();

  const recentActivities = systemAuditTrailData.slice(0, 3).map((log: any) => ({
    icon: log.success ? CheckCircle2 : AlertTriangle,
    text: `${log.action || 'action'} — ${log.resourceType || 'system'}${log.resourceId ? ` (${log.resourceId})` : ''}`,
    time: log.timestamp ? new Date(log.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '',
    color: log.success ? '#00A651' : '#E31E24',
  }));

  // Documents tab — categories derived from live ChromaDB collections
  const COLLECTION_META: Record<string, { name: string; icon: any; color: string }> = {
    audit_policies:     { name: 'Policies',             icon: FileText,    color: '#003087' },
    audit_procedures:   { name: 'Procedures',            icon: FileText,    color: '#003087' },
    evidence_library:   { name: 'Evidence',              icon: CheckCircle2,color: '#D4AF37' },
    past_audits:        { name: 'Past Audits',           icon: FolderOpen,  color: '#6C757D' },
    control_frameworks: { name: 'Control Frameworks',   icon: Activity,    color: '#00A651' },
    regulations:        { name: 'Regulations',           icon: Activity,    color: '#00A651' },
  };
  const documentCategories = docCollections.map((col: any) => {
    const meta = COLLECTION_META[col.name] || { name: col.name, icon: FileText, color: '#6C757D' };
    return { name: meta.name, count: col.document_count ?? 0, icon: meta.icon, color: meta.color };
  });

  const agentCollaboration = [
    { from: 'Document Classifier', to: 'Evidence Synthesizer', tasks: 34, type: 'Document Processing' },
    { from: 'Evidence Synthesizer', to: 'Risk Analyzer', tasks: 28, type: 'Risk Analysis' },
    { from: 'Risk Analyzer', to: 'Report Generator', tasks: 15, type: 'Report Creation' },
    { from: 'Compliance Checker', to: 'Report Generator', tasks: 12, type: 'Compliance Reports' },
    { from: 'Anomaly Detector', to: 'Risk Analyzer', tasks: 9, type: 'Risk Assessment' },
  ];

  // Workflows Tab Data — derived from live activeAudits
  const STATUS_TO_PHASE: Record<string, string> = {
    pending: 'Planning', planned: 'Planning', scheduled: 'Planning',
    in_progress: 'Fieldwork', active: 'Fieldwork', fieldwork: 'Fieldwork',
    reporting: 'Reporting', review: 'Reporting', completed: 'Reporting', draft: 'Reporting',
  };
  const workflowPipeline = activeAudits.map((a: any) => {
    const rawStatus = (a.status || '').toLowerCase();
    const phase = STATUS_TO_PHASE[rawStatus] || 'Planning';
    const deadline = a.deadline || a.due_date || a.dueDate;
    const daysLeft = deadline
      ? Math.max(0, Math.ceil((new Date(deadline).getTime() - Date.now()) / 86_400_000))
      : null;
    return {
      name: a.title || a.name || 'Untitled Audit',
      code: a.audit_code || a.auditCode || a.code || a.id?.slice(0, 8) || '—',
      phase,
      progress: a.progress ?? 0,
      assignedAgents: a.assigned_agents || a.assignedAgents || [],
      eta: daysLeft !== null ? `${daysLeft} day${daysLeft !== 1 ? 's' : ''}` : '—',
    };
  });

  // Derived from workflowPipeline (live activeAudits) — which audits are in each phase and what agents are active
  const agentOrchestration = workflowPipeline.map((w: any) => ({
    workflow: w.name,
    stage: w.phase,
    agents: liveAgents.filter((a: any) => a.status === 'active' || a.status === 'processing').map((a: any) => a.name),
    status: w.phase === 'Reporting' ? 'review' : 'active',
  }));

  // Audits past their deadline that aren't completed
  const bottleneckAlerts = workflowPipeline
    .filter((w: any) => w.eta !== '—' && parseInt(w.eta) === 0)
    .map((w: any) => ({
      workflow: w.name,
      issue: 'Deadline reached — audit not yet completed.',
      severity: 'high' as const,
      delayDays: 0,
    }));

  // Derived from live data
  const activeAgentCount = liveAgents.filter((a: any) => a.status === 'active' || a.status === 'processing').length;
  const completedAudits = activeAudits.filter((a: any) => (a.status || '').toLowerCase() === 'completed').length;
  const automationPct = activeAudits.length > 0 ? Math.round((activeAgentCount / Math.max(activeAudits.length, 1)) * 100) : 0;
  const automationStats = {
    totalWorkflows: activeAudits.length,
    automatedSteps: activeAgentCount * 12,
    manualSteps: Math.max(0, activeAudits.length * 4 - activeAgentCount),
    automationPercentage: Math.min(automationPct, 99),
    timeSaved: `${completedAudits * 18} hrs`,
    avgCycleReduction: activeAgentCount > 0 ? `${Math.min(activeAgentCount * 8, 40)}%` : '—',
  };

  // Integration status — ARAT from live API, others from env vars
  const integrationStatus = [
    {
      system: 'ARat',
      status: aratConnection?.connected ? 'connected' : aratConnection ? 'error' : 'unknown',
      detail: aratConnection?.message || 'Annual Risk Assessment',
    },
    {
      system: 'ADERM',
      status: import.meta.env.VITE_ADERM_URL ? 'configured' : 'not configured',
      detail: 'Document Management',
    },
    {
      system: 'PreRat',
      status: import.meta.env.VITE_PRERAT_URL ? 'configured' : 'not configured',
      detail: 'Pre-Risk Assessment',
    },
  ];


  // Derive live KPI counts
  const openFindings = activeAudits.reduce((sum: number, a: any) => sum + (a.findingsCount ?? 0), 0);
  const overdueCount = activeAudits.filter((a: any) => {
    const d = typeof a.deadline === 'string' ? parseInt(a.deadline) : NaN;
    return !isNaN(d) && d < 0;
  }).length;

  return (
    <div className="space-y-6">
      {/* Compact Header + KPI Row */}
      <Card className="p-4 bg-white/80 backdrop-blur-xl border border-white/30 shadow-[0_4px_20px_rgba(0,48,135,0.08)]">
        {/* Greeting row */}
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <Sun className="w-5 h-5 text-[#D4AF37]" />
            <h2 className="text-lg font-bold text-[#003087]">
              {getGreeting()}, {userData.name.split(' ')[0]}!
            </h2>
          </div>
          <p className="text-sm text-muted-foreground">
            {new Date().toLocaleDateString('en-US', { weekday: 'long', month: 'short', day: 'numeric' })}
          </p>
        </div>
        {/* KPI chips */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <div className="flex items-center gap-3 p-3 bg-[#003087]/5 rounded-lg">
            <Activity className="w-5 h-5 text-[#003087] shrink-0" />
            <div>
              <p className="text-xs text-muted-foreground">Active Audits</p>
              <p className="text-xl font-bold text-[#003087]">{activeAudits.filter((a: any) => a.progress < 100).length}</p>
            </div>
          </div>
          <div className="flex items-center gap-3 p-3 bg-[#E31E24]/5 rounded-lg">
            <AlertTriangle className="w-5 h-5 text-[#E31E24] shrink-0" />
            <div>
              <p className="text-xs text-muted-foreground">Open Findings</p>
              <p className="text-xl font-bold text-[#E31E24]">{openFindings}</p>
            </div>
          </div>
          <div className="flex items-center gap-3 p-3 bg-[#D4AF37]/5 rounded-lg">
            <ShieldAlert className="w-5 h-5 text-[#D4AF37] shrink-0" />
            <div>
              <p className="text-xs text-muted-foreground">Pending Approvals</p>
              <p className="text-xl font-bold text-[#D4AF37]">
                {pendingApprovals.length}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-3 p-3 bg-gray-50 rounded-lg">
            <Clock className="w-5 h-5 text-muted-foreground shrink-0" />
            <div>
              <p className="text-xs text-muted-foreground">Overdue</p>
              <p className={`text-xl font-bold ${overdueCount > 0 ? 'text-[#E31E24]' : 'text-[#00A651]'}`}>{overdueCount}</p>
            </div>
          </div>
        </div>
      </Card>

      {/* Loading State */}
      {isLoading && activeNav === 'dashboard' && (
        <Card className="p-6 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
          <div className="flex items-center justify-center py-12">
            <div className="text-center">
              <Loader className="w-8 h-8 animate-spin text-[#003087] mx-auto mb-4" />
              <p className="text-muted-foreground">Loading dashboard data...</p>
            </div>
          </div>
        </Card>
      )}

      {/* Error State */}
      {error && activeNav === 'dashboard' && (
        <Card className="p-6 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
          <div className="flex items-center justify-center py-12">
            <div className="text-center">
              <AlertCircle className="w-8 h-8 text-[#E31E24] mx-auto mb-4" />
              <p className="text-[#E31E24] font-semibold mb-2">Failed to load dashboard data</p>
              <p className="text-muted-foreground text-sm">{error}</p>
              <Button
                onClick={() => window.location.reload()}
                className="mt-4 bg-[#003087] hover:bg-[#003087]/90"
              >
                Retry
              </Button>
            </div>
          </div>
        </Card>
      )}

      {/* Main Content */}
      {!isLoading && !error && (
        <Card className="p-6 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
          {activeNav === 'dashboard' && (
            <>
              {/* Pending Approvals Section - Audit Head & Super Admin Only */}
              {canApprove && displayPendingApprovals.length > 0 && (
              <div className="mb-6 p-5 bg-gradient-to-r from-amber-50 to-orange-50 border-2 border-amber-400 rounded-lg">
                <div className="flex items-center justify-between mb-4">
                  <div className="flex items-center gap-2">
                    <ShieldAlert className="w-6 h-6 text-amber-700" />
                    <h3 className="text-xl font-semibold text-amber-900">Pending Approvals</h3>
                    <Badge className="bg-amber-600">{displayPendingApprovals.length}</Badge>
                  </div>
                  <Button variant="outline" size="sm" className="border-amber-600 text-amber-700 hover:bg-amber-100" onClick={() => setActiveNav('reports')}>
                    View All
                  </Button>
                </div>

                <div className="space-y-3">
                  {displayPendingApprovals.map((approval, idx) => (
                    <div key={idx} className="p-4 bg-white border border-amber-200 rounded-lg">
                      <div className="flex items-start justify-between">
                        <div className="flex-1">
                          <div className="flex items-center gap-2 mb-1">
                            <h4 className="font-semibold text-foreground">{approval.auditName}</h4>
                            <Badge
                              variant="outline"
                              className={`
                                ${(approval.risk as any)?.high > 0 ? 'border-[#E31E24] text-[#E31E24] bg-[#E31E24]/5' : ''}
                                ${(approval.risk as any)?.medium > 0 ? 'border-[#D4AF37] text-[#D4AF37] bg-[#D4AF37]/5' : ''}
                                ${(approval.risk as any)?.low > 0 ? 'border-[#00A651] text-[#00A651] bg-[#00A651]/5' : ''}
                              `}
                            >
                              {((approval.risk as any)?.high || (approval.risk as any)?.medium || (approval.risk as any)?.critical) ? 'Risk' : 'No Risk'}
                            </Badge>
                          </div>
                          <p className="text-sm text-muted-foreground mb-2">{approval.auditCode}</p>
                          <div className="flex items-center gap-4 text-xs text-muted-foreground">
                            <span className="flex items-center gap-1">
                              <UserCheck className="w-3 h-3" />
                              Submitted by: {approval.submittedBy}
                            </span>
                            <span className="flex items-center gap-1">
                              <Clock className="w-3 h-3" />
                              {approval.submittedOn}
                            </span>
                            <span className="flex items-center gap-1">
                              <FileText className="w-3 h-3" />
                              {approval.type}
                            </span>
                            <span className="flex items-center gap-1">
                              <AlertTriangle className="w-3 h-3" />
                              {(approval.findings as any[])?.length || 0} findings
                            </span>
                          </div>
                        </div>
                        <div className="flex gap-2 ml-4">
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => handleApproval(approval.auditCode, 'reject')}
                            className="border-[#E31E24] text-[#E31E24] hover:bg-[#E31E24]/10"
                          >
                            <ThumbsDown className="w-4 h-4 mr-1" />
                            Reject
                          </Button>
                          <Button
                            size="sm"
                            onClick={() => handleApproval(approval.auditCode, 'approve')}
                            className="bg-[#00A651] hover:bg-[#00A651]/90"
                          >
                            <ThumbsUp className="w-4 h-4 mr-1" />
                            Approve
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => { setCommentTargetCode(commentTargetCode === approval.auditCode ? null : approval.auditCode); setCommentText(''); }}
                          >
                            <MessageSquare className="w-4 h-4 mr-1" />
                            Comment
                          </Button>
                        </div>
                      </div>
                      {commentTargetCode === approval.auditCode && (
                        <div className="mt-3 pt-3 border-t border-amber-100">
                          <textarea
                            placeholder="Enter rejection reason or request for changes…"
                            value={commentText}
                            onChange={e => setCommentText(e.target.value)}
                            rows={2}
                            className="w-full text-sm border border-input rounded-md px-3 py-2 resize-none focus:outline-none focus:ring-2 focus:ring-[#003087]/30"
                          />
                          <div className="flex gap-2 mt-2 justify-end">
                            <Button size="sm" variant="outline" className="h-7 text-xs" onClick={() => { setCommentTargetCode(null); setCommentText(''); }}>
                              Cancel
                            </Button>
                            <Button
                              size="sm"
                              className="h-7 text-xs bg-[#E31E24] hover:bg-[#E31E24]/90"
                              disabled={!commentText.trim() || commentSending}
                              onClick={async () => {
                                setCommentSending(true);
                                try {
                                  await reportService.rejectReport(approval.auditCode, commentText);
                                  const r = await reportService.getPendingApprovals();
                                  if (r.data) setPendingApprovals(r.data.reports || []);
                                } catch {}
                                setCommentSending(false);
                                setCommentTargetCode(null);
                                setCommentText('');
                              }}
                            >
                              {commentSending ? 'Sending…' : 'Send & Reject'}
                            </Button>
                          </div>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Audit Tabs - General, HR, Finance */}
            {canAccessRestricted && (
              <div className="mb-4">
                <div className="flex items-center gap-2 mb-4">
                  <button
                    onClick={() => setSelectedAuditTab('general')}
                    className={`px-4 py-2 rounded-lg text-sm font-medium transition-all ${
                      selectedAuditTab === 'general'
                        ? 'bg-[#003087] text-white shadow-md'
                        : 'text-gray-600 hover:bg-gray-100'
                    }`}
                  >
                    General Audits
                  </button>
                  <button
                    onClick={() => setSelectedAuditTab('hr')}
                    className={`px-4 py-2 rounded-lg text-sm font-medium transition-all flex items-center gap-1 ${
                      selectedAuditTab === 'hr'
                        ? 'bg-[#E31E24] text-white shadow-md'
                        : 'text-gray-600 hover:bg-gray-100'
                    }`}
                  >
                    <ShieldAlert className="w-4 h-4" />
                    HR Audits
                    <Badge variant="outline" className="ml-1 text-xs border-current">Restricted</Badge>
                  </button>
                  <button
                    onClick={() => setSelectedAuditTab('finance')}
                    className={`px-4 py-2 rounded-lg text-sm font-medium transition-all flex items-center gap-1 ${
                      selectedAuditTab === 'finance'
                        ? 'bg-[#E31E24] text-white shadow-md'
                        : 'text-gray-600 hover:bg-gray-100'
                    }`}
                  >
                    <ShieldAlert className="w-4 h-4" />
                    Finance Audits
                    <Badge variant="outline" className="ml-1 text-xs border-current">Restricted</Badge>
                  </button>
                </div>
              </div>
            )}

            <div className="flex items-center justify-between mb-4">
              <h3 className="text-xl font-semibold text-[#003087]">
                {canAccessRestricted && selectedAuditTab === 'hr' && 'HR Audits'}
                {canAccessRestricted && selectedAuditTab === 'finance' && 'Finance Audits'}
                {(!canAccessRestricted || selectedAuditTab === 'general') && 'Active Audits'}
              </h3>
              <div className="flex gap-2">
                {canAssignAudits && (
                  <Button variant="outline" className="border-[#003087] text-[#003087] hover:bg-[#003087]/5">
                    <UserPlus className="w-4 h-4 mr-2" />
                    Assign Audit
                  </Button>
                )}
                <Button className="bg-[#003087] hover:bg-[#003087]/90" onClick={() => setNewAuditOpen(true)}>
                  <Plus className="w-4 h-4 mr-2" />
                  Start New Audit
                </Button>
              </div>
            </div>
            <div className="space-y-4">
            {/* Show audits based on selected tab */}
            {(canAccessRestricted && selectedAuditTab === 'hr' ? displayHrAudits :
              canAccessRestricted && selectedAuditTab === 'finance' ? displayFinanceAudits :
              displayActiveAudits
            ).map((audit, idx) => (
              <div
                key={idx}
                className="p-4 bg-white border border-gray-200 rounded-lg hover:shadow-md transition-all group"
              >
                {/* Top row: name + risk badge + phase */}
                <div className="flex items-start justify-between mb-2">
                  <div className="flex-1 min-w-0 mr-2">
                    <div className="flex items-center gap-2 flex-wrap mb-0.5">
                      <h4 className="font-semibold text-foreground group-hover:text-[#003087] transition-colors truncate">
                        {audit.name}
                      </h4>
                      <Badge
                        variant="outline"
                        className={`shrink-0 text-xs
                          ${(audit.risk || audit.riskLevel) === 'High' ? 'border-[#E31E24] text-[#E31E24] bg-[#E31E24]/5' : ''}
                          ${(audit.risk || audit.riskLevel) === 'Medium' ? 'border-[#D4AF37] text-[#D4AF37] bg-[#D4AF37]/5' : ''}
                          ${(audit.risk || audit.riskLevel) === 'Low' ? 'border-[#00A651] text-[#00A651] bg-[#00A651]/5' : ''}
                        `}
                      >
                        {audit.risk || audit.riskLevel} Risk
                      </Badge>
                    </div>
                    {/* Meta row: code · department · type */}
                    <div className="flex items-center gap-2 flex-wrap text-xs text-muted-foreground">
                      <span>{audit.auditCode || audit.code}</span>
                      {audit.department && <><span>·</span><span>{audit.department}</span></>}
                      {audit.auditType && <><span>·</span><span>{audit.auditType}</span></>}
                    </div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    {(audit.findingsCount ?? 0) > 0 && (
                      <Badge variant="outline" className="border-[#E31E24] text-[#E31E24] bg-[#E31E24]/5 text-xs">
                        {audit.findingsCount} findings
                      </Badge>
                    )}
                    <Badge className="bg-[#003087] text-xs">{audit.phase}</Badge>
                  </div>
                </div>

                {/* Progress bar */}
                <div className="mb-3">
                  <div className="flex items-center justify-between text-xs text-muted-foreground mb-1">
                    <span>Progress</span>
                    <span>{audit.progress}%</span>
                  </div>
                  <div className="h-1.5 bg-gray-100 rounded-full overflow-hidden">
                    <div
                      className={`h-full transition-all duration-300 ${audit.progress === 100 ? 'bg-[#00A651]' : 'bg-[#003087]'}`}
                      style={{ width: `${audit.progress}%` }}
                    />
                  </div>
                </div>

                {/* Bottom row: team + deadline + actions */}
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <div className="flex -space-x-2">
                      {audit.team.map((member: string, ti: number) => (
                        <Avatar key={ti} className="w-6 h-6 border-2 border-white">
                          <AvatarFallback className="text-xs bg-[#003087]/10 text-[#003087]">
                            {member}
                          </AvatarFallback>
                        </Avatar>
                      ))}
                    </div>
                    <div className="flex items-center gap-1 text-xs text-muted-foreground">
                      <Clock className="w-3.5 h-3.5" />
                      <span>{audit.deadline}</span>
                    </div>
                  </div>
                  <div className="flex gap-1.5">
                    <Button
                      size="sm"
                      variant="outline"
                      className="h-7 text-xs px-2"
                      onClick={() => setInsightsAudit(audit)}
                    >
                      <Sparkles className="w-3.5 h-3.5 mr-1 text-[#D4AF37]" />
                      Insights
                    </Button>
                    <Button size="sm" variant="outline" className="h-7 text-xs px-2" onClick={() => setViewAuditData(audit)}>View</Button>
                    <Button size="sm" className="bg-[#003087] hover:bg-[#003087]/90 h-7 text-xs px-2" onClick={() => setUpdateAuditData(audit)}>Update</Button>
                    <Button
                      size="sm"
                      variant={audit.progress === 100 ? "default" : "outline"}
                      disabled={audit.progress !== 100}
                      onClick={() => handleGenerateReport(audit.auditCode || audit.code, audit.name)}
                      className={`h-7 text-xs px-2 ${audit.progress === 100 ? 'bg-[#00A651] hover:bg-[#00A651]/90' : ''}`}
                    >
                      <FileDown className="w-3.5 h-3.5 mr-1" />
                      Report
                    </Button>
                  </div>
                </div>
              </div>
            ))}
            </div>
          </>
        )}

        {activeNav === 'documents' && (
          <>
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-xl font-semibold text-[#003087]">Documents</h3>
              <Button
                className="bg-[#003087] hover:bg-[#003087]/90"
                onClick={() => setIsUploadModalOpen(true)}
              >
                <Plus className="w-4 h-4 mr-2" />
                Upload Document
              </Button>
            </div>
            <div className="space-y-4">
              {/* Semantic Search Bar */}
              <div className="relative">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-muted-foreground" />
                <Sparkles className="absolute right-3 top-1/2 -translate-y-1/2 w-5 h-5 text-[#D4AF37]" />
                <input
                  type="text"
                  placeholder="Search documents using natural language..."
                  className="w-full pl-12 pr-12 py-3 bg-white border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-[#003087]/20 focus:border-[#003087]"
                />
              </div>

              {/* Smart Document Library */}
              <div>
                <div className="flex items-center justify-between mb-3">
                  <h4 className="font-semibold text-foreground">Smart Document Library</h4>
                  <Button size="sm" variant="outline">
                    <Filter className="w-4 h-4 mr-1" />
                    Filter
                  </Button>
                </div>
                <div className="grid grid-cols-4 gap-3">
                  {documentCategories.map((category, idx) => (
                    <button
                      key={idx}
                      className="p-4 bg-white border-2 border-gray-200 rounded-lg hover:border-[#003087] hover:shadow-md transition-all group"
                    >
                      <div
                        className="w-12 h-12 rounded-lg flex items-center justify-center mb-2"
                        style={{ backgroundColor: `${category.color}15` }}
                      >
                        <category.icon className="w-6 h-6" style={{ color: category.color }} />
                      </div>
                      <h5 className="text-sm font-semibold text-foreground group-hover:text-[#003087] transition-colors">
                        {category.name}
                      </h5>
                      <p className="text-xs text-muted-foreground mt-1">{category.count} documents</p>
                    </button>
                  ))}
                </div>
              </div>

              {/* Recent Uploads — requires GET /documents endpoint (not yet implemented) */}
              <div>
                <h4 className="font-semibold text-foreground mb-3">Recent Uploads</h4>
                <div className="p-6 text-center bg-gray-50 rounded-lg border border-dashed border-gray-200">
                  <Upload className="w-8 h-8 mx-auto mb-2 text-muted-foreground opacity-40" />
                  <p className="text-sm text-muted-foreground">Upload a document using the button above to see it here.</p>
                </div>
              </div>
            </div>
          </>
        )}

        {activeNav === 'workflows' && (
          <>
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-xl font-semibold text-[#003087]">Workflows</h3>
              {canConfigureWorkflows && (
                <Button className="bg-[#003087] hover:bg-[#003087]/90" onClick={() => setCreateWorkflowOpen(true)}>
                  <Plus className="w-4 h-4 mr-2" />
                  Create Workflow
                </Button>
              )}
            </div>

            <div className="space-y-6">
              {/* Active Workflow Pipeline - Kanban View */}
              <div>
                <div className="flex items-center gap-2 mb-3">
                  <Workflow className="w-5 h-5 text-[#003087]" />
                  <h4 className="font-semibold text-foreground">Active Workflow Pipeline</h4>
                </div>
                <div className="grid grid-cols-3 gap-4">
                  {['Planning', 'Fieldwork', 'Reporting'].map((phase) => (
                    <div key={phase} className="bg-gray-50 rounded-lg p-3">
                      <div className="flex items-center justify-between mb-3">
                        <h5 className="text-sm font-semibold text-foreground">{phase}</h5>
                        <Badge variant="outline" className="text-xs">
                          {workflowPipeline.filter(w => w.phase === phase).length}
                        </Badge>
                      </div>
                      <div className="space-y-2">
                        {workflowPipeline.filter(w => w.phase === phase).map((workflow, idx) => (
                          <div key={idx} className="p-3 bg-white border border-gray-200 rounded-lg hover:shadow-md transition-all cursor-move">
                            <h6 className="text-xs font-semibold text-foreground mb-1">{workflow.name}</h6>
                            <p className="text-xs text-muted-foreground mb-2">{workflow.code}</p>
                            <div className="flex items-center justify-between mb-2">
                              <div className="flex gap-1">
                                {workflow.assignedAgents.map((agent, i) => (
                                  <div key={i} className="w-5 h-5 rounded-full bg-[#003087]/10 flex items-center justify-center">
                                    <Cpu className="w-3 h-3 text-[#003087]" />
                                  </div>
                                ))}
                              </div>
                              <span className="text-xs text-muted-foreground">{workflow.eta}</span>
                            </div>
                            <div className="h-1 bg-gray-100 rounded-full overflow-hidden">
                              <div
                                className="h-full bg-[#003087] transition-all"
                                style={{ width: `${workflow.progress}%` }}
                              />
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Agent Orchestration Map & Bottleneck Alerts */}
              <div className="grid grid-cols-2 gap-4">
                {/* Agent Orchestration */}
                <div>
                  <div className="flex items-center gap-2 mb-3">
                    <Network className="w-5 h-5 text-[#003087]" />
                    <h4 className="font-semibold text-foreground">Agent Orchestration Map</h4>
                  </div>
                  <div className="space-y-2">
                    {agentOrchestration.map((item, idx) => (
                      <div key={idx} className="p-3 bg-white border border-gray-200 rounded-lg">
                        <div className="flex items-center justify-between mb-2">
                          <h5 className="text-xs font-semibold text-foreground truncate">{item.workflow}</h5>
                          <Badge
                            variant="outline"
                            className={`text-xs ${
                              item.status === 'active' ? 'border-[#00A651] text-[#00A651] bg-[#00A651]/5' : 'border-gray-400 text-gray-400'
                            }`}
                          >
                            {item.status}
                          </Badge>
                        </div>
                        <div className="flex items-center gap-2 mb-2">
                          <CircleDot className="w-3 h-3 text-[#003087]" />
                          <span className="text-xs text-muted-foreground">{item.stage}</span>
                        </div>
                        <div className="flex flex-wrap gap-1">
                          {item.agents.map((agent, i) => (
                            <Badge key={i} variant="outline" className="text-xs">
                              {agent}
                            </Badge>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Bottleneck Alerts */}
                <div>
                  <div className="flex items-center gap-2 mb-3">
                    <AlertCircle className="w-5 h-5 text-[#E31E24]" />
                    <h4 className="font-semibold text-foreground">Bottleneck Alerts</h4>
                  </div>
                  <div className="space-y-2">
                    {bottleneckAlerts.map((alert, idx) => (
                      <div
                        key={idx}
                        className={`p-3 rounded-lg border-l-4 ${
                          alert.severity === 'high' ? 'border-[#E31E24] bg-[#E31E24]/5' : 'border-[#D4AF37] bg-[#D4AF37]/5'
                        }`}
                      >
                        <div className="flex items-start justify-between mb-2">
                          <h5 className="text-xs font-semibold text-foreground">{alert.workflow}</h5>
                          <Badge
                            variant="outline"
                            className={`text-xs ${
                              alert.severity === 'high' ? 'border-[#E31E24] text-[#E31E24]' : 'border-[#D4AF37] text-[#D4AF37]'
                            }`}
                          >
                            {alert.severity}
                          </Badge>
                        </div>
                        <p className="text-xs text-muted-foreground mb-2">{alert.issue}</p>
                        <div className="flex items-center gap-2">
                          <Timer className="w-3 h-3 text-muted-foreground" />
                          <span className="text-xs text-muted-foreground">Delayed: {alert.delayDays} days</span>
                        </div>
                      </div>
                    ))}
                    {bottleneckAlerts.length === 0 && (
                      <div className="p-4 text-center text-sm text-muted-foreground bg-[#00A651]/5 rounded-lg border border-[#00A651]/20">
                        No bottlenecks detected - all workflows running smoothly!
                      </div>
                    )}
                  </div>
                </div>
              </div>

              {/* Automation Stats */}
              <div>
                <div className="flex items-center gap-2 mb-3">
                  <Zap className="w-5 h-5 text-[#D4AF37]" />
                  <h4 className="font-semibold text-foreground">Automation Statistics</h4>
                </div>
                <div className="p-4 bg-gradient-to-br from-[#003087]/5 to-[#00A651]/5 border border-[#003087]/20 rounded-lg">
                  <div className="grid grid-cols-4 gap-4 mb-4">
                    <div className="text-center">
                      <p className="text-2xl font-bold text-[#003087]">{automationStats.automationPercentage}%</p>
                      <p className="text-xs text-muted-foreground">Automated</p>
                    </div>
                    <div className="text-center">
                      <p className="text-2xl font-bold text-[#00A651]">{automationStats.timeSaved}</p>
                      <p className="text-xs text-muted-foreground">Time Saved</p>
                    </div>
                    <div className="text-center">
                      <p className="text-2xl font-bold text-[#D4AF37]">{automationStats.avgCycleReduction}</p>
                      <p className="text-xs text-muted-foreground">Cycle Reduction</p>
                    </div>
                    <div className="text-center">
                      <p className="text-2xl font-bold text-[#003087]">{automationStats.totalWorkflows}</p>
                      <p className="text-xs text-muted-foreground">Active Workflows</p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="flex-1">
                      <div className="h-2 bg-gray-200 rounded-full overflow-hidden">
                        <div
                          className="h-full bg-[#00A651]"
                          style={{ width: `${automationStats.automationPercentage}%` }}
                        />
                      </div>
                    </div>
                    <span className="text-xs text-muted-foreground">
                      {automationStats.automatedSteps} automated / {automationStats.manualSteps} manual
                    </span>
                  </div>
                </div>
              </div>

              {/* Integration Status */}
              <div>
                <div className="flex items-center gap-2 mb-3">
                  <Plug className="w-5 h-5 text-[#00A651]" />
                  <h4 className="font-semibold text-foreground">Integration Status</h4>
                </div>
                <div className="grid grid-cols-3 gap-3">
                  {integrationStatus.map((integration, idx) => {
                    const isConnected = integration.status === 'connected' || integration.status === 'configured';
                    const isError = integration.status === 'error';
                    return (
                      <div key={idx} className="p-3 bg-white border border-gray-200 rounded-lg">
                        <div className="flex items-center justify-between mb-2">
                          <h5 className="text-sm font-semibold text-foreground">{integration.system}</h5>
                          <Badge
                            variant="outline"
                            className={`text-xs ${
                              isConnected ? 'border-[#00A651] text-[#00A651] bg-[#00A651]/5' :
                              isError ? 'border-[#E31E24] text-[#E31E24] bg-[#E31E24]/5' :
                              'border-gray-400 text-gray-400 bg-gray-50'
                            }`}
                          >
                            {integration.status}
                          </Badge>
                        </div>
                        <p className="text-xs text-muted-foreground">{integration.detail}</p>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          </>
        )}

        {activeNav === 'reports' && (
          <>
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-xl font-semibold text-[#003087]">Reports & Insights</h3>
              <Button className="bg-[#003087] hover:bg-[#003087]/90" onClick={() => { setGenerateReportAuditId(undefined); setGenerateReportOpen(true); }}>
                <Plus className="w-4 h-4 mr-2" />
                Generate Report
              </Button>
            </div>

            <div className="space-y-6">
              {/* Report Gallery */}
              <div>
                <div className="flex items-center justify-between mb-3">
                  <h4 className="font-semibold text-foreground">Report Gallery</h4>
                  <div className="flex items-center gap-2">
                    <select
                      value={reportFilter}
                      onChange={e => setReportFilter(e.target.value)}
                      className="h-8 text-xs border border-input rounded-md px-2 bg-transparent cursor-pointer"
                    >
                      <option value="all">All Statuses</option>
                      <option value="Approved">Approved</option>
                      <option value="Pending Review">Pending Review</option>
                      <option value="Draft">Draft</option>
                      <option value="Issued">Issued</option>
                    </select>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => reportsList.forEach((r: any) => { if (r.id) reportService.exportReport(r.id, 'pdf').catch(() => {}); })}
                    >
                      <Download className="w-4 h-4 mr-1" />
                      Export All
                    </Button>
                  </div>
                </div>
                <div className="space-y-2">
                  {(() => {
                    const displayReports = reportsList.map((r: any) => ({
                      id: r.id,
                      name: r.title,
                      type: (r.reportType || r.report_type || 'Report').replace('_', ' '),
                      department: r.audit?.department || r.department || '—',
                      date: r.createdAt ? new Date(r.createdAt).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) : '—',
                      status: (r.status || 'draft').charAt(0).toUpperCase() + (r.status || 'draft').slice(1),
                      pages: null,
                    }));
                    const filtered = displayReports.filter((r: any) =>
                      reportFilter === 'all' || r.status.toLowerCase() === reportFilter.toLowerCase()
                    );
                    if (filtered.length === 0) return (
                      <p className="text-sm text-muted-foreground text-center py-6">No reports match the current filter.</p>
                    );
                    return filtered.map((report: any, idx: number) => (
                      <div
                        key={report.id || idx}
                        className="p-4 bg-white border border-gray-200 rounded-lg hover:shadow-md transition-all"
                      >
                        <div className="flex items-start justify-between">
                          <div className="flex-1 mr-3">
                            <div className="flex items-center gap-2 mb-1 flex-wrap">
                              <h5 className="text-sm font-semibold text-foreground">{report.name}</h5>
                              <Badge
                                variant="outline"
                                className={`text-xs ${
                                  report.status === 'Approved' ? 'border-[#00A651] text-[#00A651] bg-[#00A651]/5' :
                                  report.status === 'Issued' ? 'border-[#003087] text-[#003087] bg-[#003087]/5' :
                                  report.status === 'Submitted' ? 'border-[#D4AF37] text-[#D4AF37] bg-[#D4AF37]/5' :
                                  report.status === 'Rejected' ? 'border-[#E31E24] text-[#E31E24] bg-[#E31E24]/5' :
                                  'border-gray-400 text-gray-400 bg-gray-50'
                                }`}
                              >
                                {report.status}
                              </Badge>
                            </div>
                            <div className="flex items-center gap-3 text-xs text-muted-foreground flex-wrap">
                              <span>{report.type}</span>
                              {report.department && report.department !== '—' && <><span>·</span><span>{report.department}</span></>}
                              <span>·</span><span>{report.date}</span>
                              {report.pages && <><span>·</span><span>{report.pages} pages</span></>}
                            </div>
                          </div>
                          <div className="flex gap-1.5 shrink-0">
                            <Button size="sm" variant="outline" className="h-7 text-xs px-2">
                              <Eye className="w-3.5 h-3.5 mr-1" />
                              View
                            </Button>
                            {report.id && (
                              <>
                                <Button
                                  size="sm"
                                  variant="outline"
                                  className="h-7 text-xs px-2 border-[#E31E24] text-[#E31E24] hover:bg-[#E31E24]/5"
                                  disabled={exportingId === report.id}
                                  onClick={() => handleExportReport(report.id, 'pdf')}
                                  title="Download PDF"
                                >
                                  {exportingId === report.id ? (
                                    <Loader className="w-3.5 h-3.5 animate-spin" />
                                  ) : (
                                    <><FileDown className="w-3.5 h-3.5 mr-1" />PDF</>
                                  )}
                                </Button>
                                <Button
                                  size="sm"
                                  variant="outline"
                                  className="h-7 text-xs px-2 border-[#003087] text-[#003087] hover:bg-[#003087]/5"
                                  disabled={exportingId === report.id}
                                  onClick={() => handleExportReport(report.id, 'docx')}
                                  title="Download Word"
                                >
                                  <FileText className="w-3.5 h-3.5 mr-1" />DOCX
                                </Button>
                              </>
                            )}
                          </div>
                        </div>
                      </div>
                    ));
                  })()}
                </div>
              </div>

              {/* AI-Generated Insights */}
              <div>
                <div className="flex items-center gap-2 mb-3">
                  <Sparkles className="w-5 h-5 text-[#D4AF37]" />
                  <h4 className="font-semibold text-foreground">AI-Generated Insights</h4>
                </div>
                <div className="space-y-2">
                  {aiInsights.map((insight, idx) => (
                    <div
                      key={idx}
                      className={`p-4 rounded-lg border-l-4 ${
                        insight.severity === 'high' ? 'border-[#E31E24] bg-[#E31E24]/5' :
                        insight.severity === 'positive' ? 'border-[#00A651] bg-[#00A651]/5' :
                        'border-[#D4AF37] bg-[#D4AF37]/5'
                      }`}
                    >
                      <div className="flex items-start gap-3">
                        <div className={`w-10 h-10 rounded-lg flex items-center justify-center ${
                          insight.severity === 'high' ? 'bg-[#E31E24]/10' :
                          insight.severity === 'positive' ? 'bg-[#00A651]/10' :
                          'bg-[#D4AF37]/10'
                        }`}>
                          <insight.icon className={`w-5 h-5 ${
                            insight.severity === 'high' ? 'text-[#E31E24]' :
                            insight.severity === 'positive' ? 'text-[#00A651]' :
                            'text-[#D4AF37]'
                          }`} />
                        </div>
                        <div className="flex-1">
                          <h5 className="text-sm font-semibold text-foreground mb-1">{insight.title}</h5>
                          <p className="text-xs text-muted-foreground">{insight.description}</p>
                        </div>
                        <Button size="sm" variant="outline" onClick={() => setActiveNav('compliance')}>
                          View Details
                        </Button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                {/* Template Library */}
                <div>
                  <h4 className="font-semibold text-foreground mb-3">Template Library</h4>
                  <div className="space-y-2">
                    {reportTemplates.map((template, idx) => (
                      <div
                        key={idx}
                        className="p-3 bg-white border border-gray-200 rounded-lg hover:shadow-md transition-all cursor-pointer"
                      >
                        <div className="flex items-start justify-between mb-2">
                          <div className="flex-1">
                            <h5 className="text-sm font-semibold text-foreground mb-1">{template.name}</h5>
                            <p className="text-xs text-muted-foreground">{template.description}</p>
                          </div>
                        </div>
                        <div className="flex items-center justify-between">
                          <span className="text-xs text-muted-foreground">Used {template.usage} times</span>
                          <Button size="sm" variant="outline" onClick={() => { setGenerateReportAuditId(undefined); setGenerateReportOpen(true); }}>
                            <Plus className="w-3 h-3 mr-1" />
                            Use
                          </Button>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Approval Workflow */}
                <div>
                  <h4 className="font-semibold text-foreground mb-3">Approval Workflow</h4>
                  <div className="space-y-2">
                    {pendingApprovals.length === 0 ? (
                      <p className="text-xs text-muted-foreground text-center py-4">No reports pending approval.</p>
                    ) : pendingApprovals.map((item: any) => {
                      const status = (item.status || 'submitted');
                      const statusLabel = status.charAt(0).toUpperCase() + status.slice(1).replace('_', ' ');
                      const submittedDate = item.submittedAt ? new Date(item.submittedAt).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' }) : '—';
                      return (
                        <div key={item.id} className="p-3 bg-white border border-gray-200 rounded-lg">
                          <div className="flex items-start justify-between mb-2">
                            <div className="flex-1">
                              <h5 className="text-sm font-semibold text-foreground mb-1">{item.title}</h5>
                              <p className="text-xs text-muted-foreground mb-1">{(item.reportType || item.report_type || 'Report').replace('_', ' ')}</p>
                            </div>
                            <Badge
                              variant="outline"
                              className={`text-xs ${
                                status === 'approved' ? 'border-[#00A651] text-[#00A651]' :
                                status === 'submitted' ? 'border-[#003087] text-[#003087]' :
                                'border-[#D4AF37] text-[#D4AF37]'
                              }`}
                            >
                              {statusLabel}
                            </Badge>
                          </div>
                          <div className="flex items-center justify-between">
                            <div className="flex items-center gap-2">
                              <UserCheck className="w-3 h-3 text-muted-foreground" />
                              <span className="text-xs text-muted-foreground">Submitted {submittedDate}</span>
                            </div>
                            {canApprove && (
                              <div className="flex gap-1">
                                <Button size="sm" variant="outline" className="h-6 text-xs px-2 border-[#00A651] text-[#00A651]" onClick={() => handleApproval(item.id, 'approve')}>
                                  <ThumbsUp className="w-3 h-3 mr-1" />Approve
                                </Button>
                                <Button size="sm" variant="outline" className="h-6 text-xs px-2 border-[#E31E24] text-[#E31E24]" onClick={() => handleApproval(item.id, 'reject')}>
                                  <ThumbsDown className="w-3 h-3 mr-1" />Reject
                                </Button>
                              </div>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </div>

              {/* Export Center */}
              <div>
                <h4 className="font-semibold text-foreground mb-3">Export Center</h4>
                <div className="p-4 bg-gradient-to-br from-[#003087]/5 to-[#00A651]/5 border border-[#003087]/20 rounded-lg">
                  <p className="text-sm text-muted-foreground mb-3">
                    Export selected reports in your preferred format
                  </p>
                  <div className="flex flex-wrap gap-2">
                    <Button size="sm" variant="outline" className="gap-2">
                      <FileDown className="w-4 h-4" />
                      PDF
                    </Button>
                    <Button size="sm" variant="outline" className="gap-2">
                      <FileText className="w-4 h-4" />
                      DOCX
                    </Button>
                    <Button size="sm" variant="outline" className="gap-2">
                      <Activity className="w-4 h-4" />
                      Excel
                    </Button>
                    <Button size="sm" variant="outline" className="gap-2">
                      <FileCheck className="w-4 h-4" />
                      CSV
                    </Button>
                  </div>
                </div>
              </div>
            </div>

            {/* KPI Metrics */}
            <div className="grid grid-cols-4 gap-4 mb-6">
              {kpiData.map((kpi, idx) => (
                <div key={idx} className="p-4 bg-white border border-gray-200 rounded-lg">
                  <p className="text-xs text-muted-foreground mb-1">{kpi.label}</p>
                  <p className="text-2xl font-bold mb-1" style={{ color: kpi.color }}>{kpi.value}</p>
                  <div className="flex items-center gap-1">
                    {kpi.trend === 'up' ? (
                      <TrendingUp className="w-3 h-3 text-[#00A651]" />
                    ) : (
                      <TrendingDown className="w-3 h-3 text-[#00A651]" />
                    )}
                    <span className="text-xs text-[#00A651]">{kpi.change}</span>
                  </div>
                </div>
              ))}
            </div>

            {/* Charts */}
            <div className="grid grid-cols-2 gap-4">
              <div className="p-4 bg-white border border-gray-200 rounded-lg">
                <h4 className="font-semibold mb-4">Audit Completion Trend</h4>
                <ResponsiveContainer width="100%" height={200}>
                  <LineChart data={trendData}>
                    <XAxis dataKey="month" stroke="#6C757D" style={{ fontSize: '12px' }} />
                    <YAxis stroke="#6C757D" style={{ fontSize: '12px' }} />
                    <Tooltip />
                    <Line type="monotone" dataKey="audits" stroke="#003087" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>

              <div className="p-4 bg-white border border-gray-200 rounded-lg">
                <h4 className="font-semibold mb-4">Risk Distribution</h4>
                <ResponsiveContainer width="100%" height={200}>
                  <PieChart>
                    <Pie
                      data={riskData}
                      cx="50%"
                      cy="50%"
                      innerRadius={50}
                      outerRadius={80}
                      paddingAngle={5}
                      dataKey="value"
                    >
                      {riskData.map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>
          </>
        )}

        {activeNav === 'agents' && (
          <>
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-xl font-semibold text-[#003087]">AI Agents</h3>
              <Button className="bg-[#003087] hover:bg-[#003087]/90" onClick={() => setConfigureAgentData({ name: 'New Agent', status: 'idle', priority: 'normal', maxConcurrentTasks: 3 })}>
                <Plus className="w-4 h-4 mr-2" />
                Configure Agent
              </Button>
            </div>

            <div className="space-y-6">
              {/* Agent Activity Grid */}
              <div>
                <div className="flex items-center gap-2 mb-3">
                  <Zap className="w-5 h-5 text-[#D4AF37]" />
                  <h4 className="font-semibold text-foreground">Agent Activity Grid</h4>
                </div>
                <div className="space-y-2">
                  {liveAgents.length === 0 ? (
                    <p className="text-sm text-muted-foreground text-center py-6">No agent data available.</p>
                  ) : liveAgents.map((agent: any) => (
                    <div
                      key={agent.id}
                      className="p-4 bg-white border border-gray-200 rounded-lg hover:shadow-md transition-all"
                    >
                      <div className="flex items-start justify-between mb-3">
                        <div className="flex-1">
                          <div className="flex items-center gap-2 mb-1">
                            <h5 className="text-sm font-semibold text-foreground">{agent.name}</h5>
                            <Badge
                              variant="outline"
                              className={`text-xs ${
                                agent.status === 'active' ? 'border-[#00A651] text-[#00A651] bg-[#00A651]/5' :
                                agent.status === 'processing' ? 'border-[#003087] text-[#003087] bg-[#003087]/5' :
                                agent.status === 'idle' ? 'border-gray-400 text-gray-400 bg-gray-50' :
                                'border-[#D4AF37] text-[#D4AF37] bg-[#D4AF37]/5'
                              }`}
                            >
                              {agent.status}
                            </Badge>
                          </div>
                          <p className="text-xs text-muted-foreground mb-2">{agent.activity || agent.description || '—'}</p>
                          {agent.progress != null && (
                            <div className="h-1.5 bg-gray-100 rounded-full overflow-hidden">
                              <div className="h-full bg-[#003087] transition-all" style={{ width: `${agent.progress}%` }} />
                            </div>
                          )}
                        </div>
                        <div className="flex gap-2 ml-3">
                          <Button size="sm" variant="outline" onClick={() => setConfigureAgentData({ id: agent.id, name: agent.name })}>
                            <Settings className="w-4 h-4" />
                          </Button>
                          {agent.status === 'active' || agent.status === 'processing' ? (
                            <Button size="sm" variant="outline"><PauseCircle className="w-4 h-4" /></Button>
                          ) : (
                            <Button size="sm" variant="outline"><PlayCircle className="w-4 h-4" /></Button>
                          )}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Agent Collaboration Network */}
              <div>
                <div className="flex items-center gap-2 mb-3">
                  <Network className="w-5 h-5 text-[#003087]" />
                  <h4 className="font-semibold text-foreground">Agent Collaboration Network</h4>
                </div>
                <div className="p-4 bg-white border border-gray-200 rounded-lg">
                  <div className="space-y-3">
                    {agentCollaboration.map((collab, idx) => (
                      <div key={idx} className="flex items-center gap-3 p-3 bg-gray-50 rounded-lg">
                        <div className="flex-1 flex items-center gap-3">
                          <div className="px-3 py-2 bg-[#003087]/10 rounded-lg text-xs font-medium text-[#003087]">
                            {collab.from}
                          </div>
                          <ArrowRightLeft className="w-4 h-4 text-muted-foreground" />
                          <div className="px-3 py-2 bg-[#00A651]/10 rounded-lg text-xs font-medium text-[#00A651]">
                            {collab.to}
                          </div>
                        </div>
                        <div className="text-right">
                          <p className="text-sm font-semibold text-foreground">{collab.tasks} tasks</p>
                          <p className="text-xs text-muted-foreground">{collab.type}</p>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              {/* Model Information & Performance Dashboard */}
              <div className="grid grid-cols-2 gap-4">
                {/* LLM Models */}
                <div>
                  <div className="flex items-center gap-2 mb-3">
                    <Cpu className="w-5 h-5 text-[#D4AF37]" />
                    <h4 className="font-semibold text-foreground">LLM Models</h4>
                  </div>
                  <div className="space-y-2">
                    {ollamaStatus === 'loading' && (
                      <p className="text-xs text-muted-foreground text-center py-4">Connecting to Ollama…</p>
                    )}
                    {ollamaStatus === 'offline' && (
                      <p className="text-xs text-[#E31E24] text-center py-4">Ollama is offline.</p>
                    )}
                    {ollamaStatus === 'healthy' && systemLLMModels.length === 0 && (
                      <p className="text-xs text-muted-foreground text-center py-4">No models loaded.</p>
                    )}
                    {systemLLMModels.map((model: any, idx: number) => {
                      const sizeMb = model.size ? Math.round(model.size / 1_000_000) : null;
                      const sizeStr = sizeMb ? (sizeMb >= 1000 ? `${(sizeMb / 1000).toFixed(1)} GB` : `${sizeMb} MB`) : null;
                      return (
                        <div key={idx} className="p-3 bg-white border border-gray-200 rounded-lg">
                          <div className="flex items-center justify-between mb-2">
                            <h5 className="text-sm font-semibold text-foreground">{model.name || model.model}</h5>
                            {sizeStr && <Badge variant="outline" className="text-xs">{sizeStr}</Badge>}
                          </div>
                          <div className="text-xs text-muted-foreground">
                            {model.details?.parameter_size && <span className="mr-3">Params: {model.details.parameter_size}</span>}
                            {model.details?.quantization_level && <span>Quant: {model.details.quantization_level}</span>}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>

                {/* Agent Logs */}
                <div>
                  <div className="flex items-center gap-2 mb-3">
                    <FileType className="w-5 h-5 text-[#00A651]" />
                    <h4 className="font-semibold text-foreground">Agent Logs</h4>
                  </div>
                  <div className="space-y-2">
                    {agentLogs.map((log, idx) => (
                      <div key={idx} className="p-3 bg-white border border-gray-200 rounded-lg">
                        <div className="flex items-center justify-between mb-1">
                          <h5 className="text-xs font-semibold text-[#003087]">{log.agent}</h5>
                          <span className="text-xs text-muted-foreground">{log.timestamp}</span>
                        </div>
                        <p className="text-xs text-muted-foreground mb-2">{log.decision}</p>
                        <div className="flex items-center gap-2">
                          <Gauge className="w-3 h-3 text-[#D4AF37]" />
                          <div className="flex-1">
                            <div className="h-1 bg-gray-100 rounded-full overflow-hidden">
                              <div
                                className="h-full bg-[#D4AF37] transition-all"
                                style={{ width: `${log.confidence}%` }}
                              />
                            </div>
                          </div>
                          <span className="text-xs font-medium text-[#D4AF37]">{log.confidence}%</span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              {/* Configuration Panel */}
              <div>
                <div className="flex items-center gap-2 mb-3">
                  <Settings className="w-5 h-5 text-[#003087]" />
                  <h4 className="font-semibold text-foreground">Configuration Panel</h4>
                </div>
                <div className="p-4 bg-gradient-to-br from-[#003087]/5 to-[#00A651]/5 border border-[#003087]/20 rounded-lg">
                  <div className="grid grid-cols-3 gap-3 mb-4">
                    <Button variant="outline" className="gap-2">
                      <Target className="w-4 h-4" />
                      Set Priorities
                    </Button>
                    <Button variant="outline" className="gap-2">
                      <ListChecks className="w-4 h-4" />
                      Assign Tasks
                    </Button>
                    <Button variant="outline" className="gap-2">
                      <Settings className="w-4 h-4" />
                      Fine-tune Behaviors
                    </Button>
                  </div>
                  <p className="text-xs text-muted-foreground text-center">
                    Configure agent behaviors, priorities, and task assignments for optimal audit performance
                  </p>
                </div>
              </div>
            </div>
          </>
        )}

        {/* Compliance Score Dashboard */}
        {activeNav === 'compliance' && (
          <ComplianceScore />
        )}

        {/* Audit Timeline / Gantt */}
        {activeNav === 'timeline' && (
          <AuditTimeline />
        )}

        {/* Findings Tracker */}
        {activeNav === 'findings' && (
          <div className="space-y-4">
            {/* Sub-tab selector */}
            <div className="flex items-center gap-2">
              <button
                onClick={() => setFindingsSubTab('tracker')}
                className={`px-3 py-1.5 rounded-md text-sm font-medium transition-all ${
                  findingsSubTab === 'tracker'
                    ? 'bg-[#003087] text-white'
                    : 'bg-white text-muted-foreground border border-gray-200 hover:border-gray-400'
                }`}
              >
                Findings Tracker
              </button>
              <button
                onClick={() => setFindingsSubTab('draft')}
                className={`px-3 py-1.5 rounded-md text-sm font-medium transition-all ${
                  findingsSubTab === 'draft'
                    ? 'bg-[#003087] text-white'
                    : 'bg-white text-muted-foreground border border-gray-200 hover:border-gray-400'
                }`}
              >
                <Sparkles className="w-3.5 h-3.5 inline mr-1" />
                AI Draft Generator
              </button>
            </div>

            {findingsSubTab === 'tracker' && <FindingsTracker />}
            {findingsSubTab === 'draft' && <DraftFindingsGenerator auditId="" auditName="" />}
          </div>
        )}

        {/* Security & 2FA Settings */}
        {activeNav === 'security' && (
          <TwoFactorSettings />
        )}

        {/* Audit Comparison */}
        {activeNav === 'comparison' && (
          <AuditComparison />
        )}

        {/* Natural Language Search */}
        {activeNav === 'search' && (
          <NaturalLanguageSearch />
        )}

        {/* Policy Library */}
        {activeNav === 'policy-library' && (
          <PolicyLibrary />
        )}

        {/* Evidence Vault */}
        {activeNav === 'evidence-vault' && (
          <EvidenceVault />
        )}

        {/* Document Review */}
        {activeNav === 'document-review' && (
          <DocumentReview />
        )}

        {/* Risk Heatmap */}
        {activeNav === 'heatmap' && (
          <RiskHeatmap />
        )}

        {/* Report Templates */}
        {activeNav === 'report-templates' && (
          <ReportTemplates onGenerateReport={(tpl) => { setGenerateReportAuditId(undefined); setGenerateReportTemplate(tpl); setGenerateReportOpen(true); }} />
        )}

        {/* Workflow Automation Guide */}
        {activeNav === 'workflow-guide' && (
          <WorkflowGuide />
        )}

        {/* Best Practices Library */}
        {activeNav === 'best-practices' && (
          <BestPractices />
        )}

        {/* Documentation & FAQ */}
        {activeNav === 'docs-faq' && (
          <DocsAndFaq />
        )}

        {/* ARat Audit Plan & Capacity */}
        {activeNav === 'audit-plan' && (
          <ARatAuditPlan />
        )}

        {/* ADERM Reconciliation Dashboard — SUPER_ADMIN only */}
        {activeNav === 'aderm-reconciliation' && user?.role === UserRole.SUPER_ADMIN && (
          <AdermReconciliation />
        )}

        {/* ECAP Forma */}
        {activeNav === 'forma' && (
          <FormaModule />
        )}

        {activeNav === 'system' && user?.role === UserRole.SUPER_ADMIN && (
          <>
            <h2 className="text-2xl font-bold text-[#003087] mb-6">System Administration</h2>

            {/* Infrastructure Health Cards */}
            <div className="mb-6">
              <h3 className="text-xl font-semibold text-[#003087] mb-4">Infrastructure Health</h3>
              <div className="grid grid-cols-2 gap-4">
                {infrastructureHealth.map((system, idx) => (
                  <div key={idx} className="p-5 bg-white border-2 border-gray-200 rounded-lg hover:shadow-lg transition-all">
                    <div className="flex items-start justify-between mb-4">
                      <div className="flex items-center gap-3">
                        <div
                          className="w-12 h-12 rounded-xl flex items-center justify-center"
                          style={{ backgroundColor: `${system.color}15` }}
                        >
                          <system.icon className="w-6 h-6" style={{ color: system.color }} />
                        </div>
                        <div>
                          <h4 className="font-semibold text-foreground">{system.name}</h4>
                          <Badge
                            className={`mt-1 ${
                              system.status === 'healthy' ? 'bg-[#00A651]' :
                              system.status === 'loading' ? 'bg-gray-400' : 'bg-[#E31E24]'
                            }`}
                          >
                            {system.status.toUpperCase()}
                          </Badge>
                        </div>
                      </div>
                      <div className="text-right">
                        <p className="text-xs text-muted-foreground">Uptime</p>
                        <p className="text-sm font-semibold text-[#00A651]">{system.uptime}</p>
                      </div>
                    </div>

                    <div className="space-y-2 mb-3">
                      <div className="flex items-center justify-between text-xs">
                        <span className="text-muted-foreground">CPU Usage</span>
                        <span className="font-medium">{system.cpu}%</span>
                      </div>
                      <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
                        <div
                          className="h-full transition-all"
                          style={{
                            width: `${system.cpu}%`,
                            backgroundColor: system.cpu > 80 ? '#E31E24' : system.cpu > 60 ? '#D4AF37' : '#00A651'
                          }}
                        />
                      </div>
                    </div>

                    <div className="space-y-2">
                      <div className="flex items-center justify-between text-xs">
                        <span className="text-muted-foreground">Memory Usage</span>
                        <span className="font-medium">{system.memory}%</span>
                      </div>
                      <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
                        <div
                          className="h-full transition-all"
                          style={{
                            width: `${system.memory}%`,
                            backgroundColor: system.memory > 80 ? '#E31E24' : system.memory > 60 ? '#D4AF37' : '#00A651'
                          }}
                        />
                      </div>
                    </div>

                    <div className="mt-4 p-3 bg-gray-50 rounded text-xs">
                      {Object.entries(system.details).map(([key, value]) => (
                        <div key={key} className="flex justify-between py-1">
                          <span className="text-muted-foreground">{key.replace('_', ' ')}:</span>
                          <span className="font-medium">{String(value)}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* User Management Table */}
            <div className="mb-6">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-xl font-semibold text-[#003087]">User Management</h3>
                <Button className="bg-[#003087] hover:bg-[#003087]/90" onClick={() => setAddUserOpen(true)}>
                  <Plus className="w-4 h-4 mr-2" />
                  Add User
                </Button>
              </div>
              <div className="bg-white border border-gray-200 rounded-lg overflow-x-auto">
                <table className="w-full min-w-[700px]">
                  <thead className="bg-gray-50 border-b border-gray-200">
                    <tr>
                      <th className="px-4 py-3 text-left text-xs font-semibold text-gray-700 uppercase whitespace-nowrap">User</th>
                      <th className="px-4 py-3 text-left text-xs font-semibold text-gray-700 uppercase whitespace-nowrap">Role</th>
                      <th className="px-4 py-3 text-left text-xs font-semibold text-gray-700 uppercase whitespace-nowrap">Status</th>
                      <th className="px-4 py-3 text-left text-xs font-semibold text-gray-700 uppercase whitespace-nowrap">Last Login</th>
                      <th className="px-4 py-3 text-left text-xs font-semibold text-gray-700 uppercase whitespace-nowrap">Audits</th>
                      <th className="px-4 py-3 text-right text-xs font-semibold text-gray-700 uppercase whitespace-nowrap">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-200">
                    {systemUserList.length === 0 && (
                      <tr><td colSpan={6} className="px-4 py-6 text-center text-sm text-muted-foreground">{isLoading ? 'Loading users…' : 'No users found.'}</td></tr>
                    )}
                    {systemUserList.map((u: any) => {
                      const systemUser = {
                        id: u.id,
                        name: `${u.firstName || u.first_name || ''} ${u.lastName || u.last_name || ''}`.trim(),
                        email: u.email,
                        role: (u.role || '').replace(/_/g, ' '),
                        status: (u.isActive ?? u.is_active) ? 'active' : 'inactive',
                        lastLogin: u.lastLoginAt || u.lastLogin || u.last_login || '—',
                        auditsCompleted: u.auditsCompleted ? Number(u.auditsCompleted) : 0,
                      };
                      return (
                      <tr key={systemUser.id} className="hover:bg-gray-50 transition-colors">
                        <td className="px-4 py-3">
                          <div>
                            <p className="font-medium text-sm">{systemUser.name}</p>
                            <p className="text-xs text-muted-foreground">{systemUser.email}</p>
                          </div>
                        </td>
                        <td className="px-4 py-3">
                          <Badge variant="outline" className="border-[#003087] text-[#003087]">
                            {systemUser.role}
                          </Badge>
                        </td>
                        <td className="px-4 py-3">
                          <Badge className={systemUser.status === 'active' ? 'bg-[#00A651]' : 'bg-gray-500'}>
                            {systemUser.status}
                          </Badge>
                        </td>
                        <td className="px-4 py-3 text-sm text-muted-foreground">{systemUser.lastLogin}</td>
                        <td className="px-4 py-3 text-sm font-medium">{systemUser.auditsCompleted}</td>
                        <td className="px-4 py-3 text-right">
                          <div className="flex gap-2 justify-end">
                            <Button size="sm" variant="outline" onClick={() => setEditUserData(systemUser)}>
                              <Settings className="w-3 h-3" />
                            </Button>
                          </div>
                        </td>
                      </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>

            {/* LLM Models Management */}
            <div className="mb-6">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-xl font-semibold text-[#003087]">Agent Model Management</h3>
                <Badge className={ollamaStatus === 'healthy' ? 'bg-[#00A651]' : ollamaStatus === 'loading' ? 'bg-gray-400' : 'bg-[#E31E24]'}>
                  Ollama {ollamaStatus === 'loading' ? 'connecting…' : ollamaStatus}
                </Badge>
              </div>

              {ollamaStatus === 'loading' && (
                <div className="space-y-3">
                  {[1,2,3].map(i => <div key={i} className="h-28 bg-gray-100 rounded-lg animate-pulse" />)}
                </div>
              )}

              {ollamaStatus === 'offline' && (
                <div className="p-6 bg-red-50 border border-red-200 rounded-lg text-center">
                  <AlertCircle className="w-8 h-8 text-[#E31E24] mx-auto mb-2" />
                  <p className="text-sm text-red-700 font-medium">Cannot reach Ollama service</p>
                  <p className="text-xs text-red-500 mt-1">Check that Ollama is running on the host machine</p>
                </div>
              )}

              {ollamaStatus === 'healthy' && systemLLMModels.length === 0 && (
                <div className="p-6 bg-gray-50 border border-gray-200 rounded-lg text-center">
                  <Cpu className="w-8 h-8 text-gray-400 mx-auto mb-2" />
                  <p className="text-sm text-muted-foreground">No models installed in Ollama</p>
                </div>
              )}

              {ollamaStatus === 'healthy' && systemLLMModels.length > 0 && (
                <div className="grid grid-cols-1 gap-4">
                  {systemLLMModels.map((model, idx) => {
                    const isLoaded = model.status === 'loaded';
                    const statusColor = isLoaded ? 'bg-[#00A651]' : 'bg-[#003087]';
                    const statusLabel = isLoaded ? 'loaded' : 'installed';
                    return (
                      <div key={idx} className="p-5 bg-white border border-gray-200 rounded-lg">
                        <div className="flex items-start justify-between mb-4">
                          <div className="flex items-center gap-3">
                            <div className="w-12 h-12 rounded-xl bg-[#003087]/10 flex items-center justify-center">
                              <Cpu className="w-6 h-6 text-[#003087]" />
                            </div>
                            <div>
                              <h4 className="font-semibold text-lg">{model.name}</h4>
                              <p className="text-xs text-muted-foreground">
                                {[model.parameter_size, model.quantization, model.size].filter(Boolean).join(' • ')}
                              </p>
                            </div>
                          </div>
                          <div className="flex gap-2 items-center">
                            <Badge className={statusColor}>{statusLabel}</Badge>
                            <Button size="sm" variant="outline" onClick={() => setConfigureModelData(model)}>
                              <Settings className="w-3 h-3 mr-1" />
                              Configure
                            </Button>
                          </div>
                        </div>
                        <div className="grid grid-cols-3 gap-4 text-sm">
                          <div className="p-3 bg-gray-50 rounded">
                            <p className="text-xs text-muted-foreground mb-1">Family</p>
                            <p className="font-semibold capitalize">{model.family || '—'}</p>
                          </div>
                          <div className="p-3 bg-gray-50 rounded">
                            <p className="text-xs text-muted-foreground mb-1">Parameters</p>
                            <p className="font-semibold">{model.parameter_size || '—'}</p>
                          </div>
                          <div className="p-3 bg-gray-50 rounded">
                            <p className="text-xs text-muted-foreground mb-1">Disk Size</p>
                            <p className="font-semibold">{model.size || '—'}</p>
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {/* Integration Health Quick-Links */}
            <div className="mb-6">
              <h3 className="text-xl font-semibold text-[#003087] mb-4">Integration Monitoring</h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <button
                  onClick={() => setActiveNav('aderm-reconciliation')}
                  className="flex items-center gap-4 p-4 bg-white border-2 border-gray-200 rounded-xl hover:border-[#003087] hover:shadow-md transition-all text-left"
                >
                  <div className="w-10 h-10 rounded-xl bg-[#003087]/10 flex items-center justify-center shrink-0">
                    <Activity className="w-5 h-5 text-[#003087]" />
                  </div>
                  <div>
                    <p className="font-semibold text-[#003087]">ADERM Reconciliation</p>
                    <p className="text-xs text-gray-500">Webhook delivery health, retries &amp; failures</p>
                  </div>
                </button>
              </div>
            </div>

            {/* System Audit Trail */}
            <div className="mb-6">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-xl font-semibold text-[#003087]">System Audit Trail</h3>
                <Button variant="outline" size="sm" onClick={async () => {
                  const result = await api.get<{ logs: any[] }>('/system/audit-logs', { limit: 500 });
                  const logs = result.data?.logs || [];
                  const csv = [
                    'Timestamp,User ID,Action,Resource Type,Resource ID,Success,IP Address',
                    ...logs.map((l: any) => [l.timestamp, l.user_id || '', l.action, l.resource_type, l.resource_id || '', l.success, l.ip_address || ''].join(','))
                  ].join('\n');
                  const blob = new Blob([csv], { type: 'text/csv' });
                  const url = URL.createObjectURL(blob);
                  const a = document.createElement('a');
                  a.href = url; a.download = `aura-audit-logs-${new Date().toISOString().slice(0,10)}.csv`; a.click();
                  URL.revokeObjectURL(url);
                }}>
                  <Download className="w-4 h-4 mr-2" />
                  Export Logs
                </Button>
              </div>
              <div className="bg-white border border-gray-200 rounded-lg overflow-hidden">
                <table className="w-full text-sm">
                  <thead className="bg-gray-50 border-b border-gray-200">
                    <tr>
                      <th className="px-4 py-3 text-left text-xs font-semibold text-gray-700 uppercase">Timestamp</th>
                      <th className="px-4 py-3 text-left text-xs font-semibold text-gray-700 uppercase">User</th>
                      <th className="px-4 py-3 text-left text-xs font-semibold text-gray-700 uppercase">Action</th>
                      <th className="px-4 py-3 text-left text-xs font-semibold text-gray-700 uppercase">Resource</th>
                      <th className="px-4 py-3 text-left text-xs font-semibold text-gray-700 uppercase">IP Address</th>
                      <th className="px-4 py-3 text-left text-xs font-semibold text-gray-700 uppercase">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-200">
                    {systemAuditTrail.map((log, idx) => (
                      <tr key={idx} className="hover:bg-gray-50 transition-colors">
                        <td className="px-4 py-2 text-xs text-muted-foreground">{log.timestamp}</td>
                        <td className="px-4 py-2 font-medium">{log.user}</td>
                        <td className="px-4 py-2">{log.action}</td>
                        <td className="px-4 py-2 font-mono text-xs">{log.resource}</td>
                        <td className="px-4 py-2 text-xs text-muted-foreground">{log.ipAddress}</td>
                        <td className="px-4 py-2">
                          <Badge
                            className={
                              log.status === 'success' ? 'bg-[#00A651]' : 'bg-[#E31E24]'
                            }
                          >
                            {log.status}
                          </Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </>
        )}
      </Card>
      )}

      {/* Recent Activity Feed */}
      <Card className="p-6 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
        <h3 className="font-semibold text-[#003087] mb-4">Recent Activity</h3>
        <div className="space-y-3">
          {recentActivities.map((activity, idx) => (
            <div key={idx} className="flex items-start gap-3 p-3 bg-gray-50 rounded-lg hover:bg-gray-100 transition-colors">
              <div
                className="w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0"
                style={{ backgroundColor: `${activity.color}20` }}
              >
                <activity.icon className="w-4 h-4" style={{ color: activity.color }} />
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-sm text-foreground">{activity.text}</p>
                <p className="text-xs text-muted-foreground mt-1">{activity.time}</p>
              </div>
            </div>
          ))}
        </div>
      </Card>

      {/* Document Upload Modal */}
      <DocumentUploadModal
        isOpen={isUploadModalOpen}
        onClose={() => setIsUploadModalOpen(false)}
        onUpload={handleDocumentUpload}
      />

      {/* Action Modals */}
      <NewAuditModal
        open={newAuditOpen}
        onClose={() => setNewAuditOpen(false)}
        onCreated={async () => {
          const r = await auditService.getAudits();
          if (r.data) setActiveAudits(r.data.audits || []);
        }}
        user={user}
      />
      <CreateWorkflowModal
        open={createWorkflowOpen}
        onClose={() => setCreateWorkflowOpen(false)}
        onCreated={() => {}}
        audits={activeAudits}
      />
      <GenerateReportModal
        open={generateReportOpen}
        onClose={() => { setGenerateReportOpen(false); setGenerateReportTemplate(undefined); }}
        onCreated={() => {}}
        audits={activeAudits}
        preselectedAuditId={generateReportAuditId}
        preselectedTemplate={generateReportTemplate}
      />
      <AddUserModal
        open={addUserOpen}
        onClose={() => setAddUserOpen(false)}
        onCreated={() => {}}
      />
      {editUserData && (
        <EditUserModal
          open={!!editUserData}
          onClose={() => setEditUserData(null)}
          onSaved={() => setEditUserData(null)}
          userData={editUserData}
        />
      )}
      {viewAuditData && (
        <ViewAuditModal
          open={!!viewAuditData}
          onClose={() => setViewAuditData(null)}
          audit={viewAuditData}
        />
      )}
      {updateAuditData && (
        <UpdateAuditModal
          open={!!updateAuditData}
          onClose={() => setUpdateAuditData(null)}
          onUpdated={() => { setUpdateAuditData(null); }}
          audit={updateAuditData}
        />
      )}
      {configureAgentData && (
        <ConfigureAgentModal
          open={!!configureAgentData}
          onClose={() => setConfigureAgentData(null)}
          agent={configureAgentData}
        />
      )}
      {configureModelData && (
        <ConfigureModelModal
          open={!!configureModelData}
          onClose={() => setConfigureModelData(null)}
          model={configureModelData}
        />
      )}
      {insightsAudit && (
        <AuditInsightsDialog
          audit={insightsAudit}
          onClose={() => setInsightsAudit(null)}
        />
      )}
    </div>
  );
}
