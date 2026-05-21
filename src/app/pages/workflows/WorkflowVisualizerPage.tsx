import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ArrowLeft, Play, Cpu, CheckCircle, XCircle, Clock,
  RefreshCw, ChevronRight, Zap, BarChart2,
} from 'lucide-react';
import { Badge } from '../../components/ui/badge';
import { Button } from '../../components/ui/button';
import { api } from '../../../services/api';

interface WorkflowTemplate {
  id: string;
  name: string;
  description: string;
  steps: string[];
  agents: string[];
  estimated_duration?: string;
}

interface WorkflowStatus {
  task_id: string;
  status: 'pending' | 'started' | 'success' | 'failure' | 'revoked';
  workflow_type?: string;
  result?: any;
  error?: string;
  started_at?: string;
  completed_at?: string;
}

const statusColor: Record<string, string> = {
  pending: 'bg-[#FDB71A]/10 border-[#FDB71A] text-[#FDB71A]',
  started: 'bg-[#003087]/10 border-[#003087] text-[#003087]',
  success: 'bg-[#00A651]/10 border-[#00A651] text-[#00A651]',
  failure: 'bg-[#E31E24]/10 border-[#E31E24] text-[#E31E24]',
  revoked: 'bg-gray-100 border-gray-400 text-gray-400',
};

const statusIcon: Record<string, JSX.Element> = {
  pending: <Clock className="w-4 h-4" />,
  started: <RefreshCw className="w-4 h-4 animate-spin" />,
  success: <CheckCircle className="w-4 h-4" />,
  failure: <XCircle className="w-4 h-4" />,
  revoked: <XCircle className="w-4 h-4" />,
};

const agentColor: Record<string, string> = {
  DocumentProcessorAgent: 'bg-blue-100 text-blue-700',
  EvidenceAnalyzerAgent: 'bg-purple-100 text-purple-700',
  RiskAssessorAgent: 'bg-orange-100 text-orange-700',
  ComplianceAuditorAgent: 'bg-red-100 text-red-700',
  ReportGeneratorAgent: 'bg-green-100 text-green-700',
  AnomalyDetectorAgent: 'bg-yellow-100 text-yellow-700',
};

export const WorkflowVisualizerPage = () => {
  const navigate = useNavigate();
  const [templates, setTemplates] = useState<WorkflowTemplate[]>([]);
  const [runningJobs, setRunningJobs] = useState<WorkflowStatus[]>([]);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState<WorkflowTemplate | null>(null);
  const [launching, setLaunching] = useState(false);
  const [launchError, setLaunchError] = useState('');

  const loadTemplates = async () => {
    const res = await api.get<{ workflows: WorkflowTemplate[] }>('/workflows/list');
    setTemplates(res.data?.workflows ?? []);
    setLoading(false);
  };

  useEffect(() => { loadTemplates(); }, []);

  // Poll status for started jobs
  useEffect(() => {
    const started = runningJobs.filter(j => j.status === 'started' || j.status === 'pending');
    if (started.length === 0) return;
    const interval = setInterval(async () => {
      const updated = await Promise.all(
        started.map(j => api.get<WorkflowStatus>(`/workflows/status/${j.task_id}`).then(r => r.data))
      );
      setRunningJobs(prev =>
        prev.map(j => updated.find(u => u?.task_id === j.task_id) ?? j)
      );
    }, 3000);
    return () => clearInterval(interval);
  }, [runningJobs]);

  const handleLaunch = async (wf: WorkflowTemplate) => {
    setLaunching(true);
    setLaunchError('');
    const res = await api.post<{ task_id: string; status: string }>('/workflows/run', {
      workflow_type: wf.id,
      initial_payload: {},
    });
    setLaunching(false);
    if (res.error || !res.data) {
      setLaunchError(res.error ?? 'Failed to start workflow');
      return;
    }
    setRunningJobs(prev => [
      { task_id: res.data!.task_id, status: 'pending', workflow_type: wf.id },
      ...prev,
    ]);
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-50 to-gray-100 p-6">
      <button
        onClick={() => navigate(-1)}
        className="flex items-center gap-2 text-sm text-muted-foreground hover:text-[#003087] mb-6 transition-colors"
      >
        <ArrowLeft className="w-4 h-4" /> Back
      </button>

      {/* Header */}
      <div className="mb-8">
        <div className="flex items-center gap-3 mb-2">
          <div className="w-12 h-12 rounded-xl bg-[#003087]/10 flex items-center justify-center">
            <Cpu className="w-6 h-6 text-[#003087]" />
          </div>
          <div>
            <h1 className="text-3xl font-bold text-[#003087]">Workflow Visualizer</h1>
            <p className="text-sm text-muted-foreground">Launch and monitor AI agent workflows in real time</p>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Template list */}
        <div className="lg:col-span-1">
          <h2 className="text-base font-semibold text-[#003087] mb-3 flex items-center gap-2">
            <Zap className="w-4 h-4" /> Available Workflows
          </h2>
          {loading ? (
            <div className="text-center py-12">
              <div className="w-6 h-6 border-4 border-[#003087] border-t-transparent rounded-full animate-spin mx-auto mb-2" />
            </div>
          ) : templates.length === 0 ? (
            <div className="text-center py-12 text-muted-foreground text-sm">
              No workflows available
            </div>
          ) : (
            <div className="space-y-3">
              {templates.map((wf) => (
                <button
                  key={wf.id}
                  onClick={() => setSelected(selected?.id === wf.id ? null : wf)}
                  className={`w-full text-left p-4 border-2 rounded-xl transition-all ${
                    selected?.id === wf.id
                      ? 'border-[#003087] bg-[#003087]/5'
                      : 'border-gray-200 bg-white hover:border-[#003087]/30'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-sm font-semibold text-[#003087]">{wf.name}</p>
                      <p className="text-xs text-muted-foreground mt-0.5 line-clamp-2">{wf.description}</p>
                    </div>
                    <ChevronRight className={`w-4 h-4 text-[#003087] transition-transform ${selected?.id === wf.id ? 'rotate-90' : ''}`} />
                  </div>
                  {wf.estimated_duration && (
                    <div className="mt-2 flex items-center gap-1 text-xs text-muted-foreground">
                      <Clock className="w-3 h-3" /> {wf.estimated_duration}
                    </div>
                  )}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Detail + launch panel */}
        <div className="lg:col-span-2 space-y-6">
          {selected ? (
            <div className="bg-white border border-gray-200 rounded-xl p-6 shadow-sm">
              <div className="flex items-start justify-between mb-4">
                <div>
                  <h3 className="text-lg font-bold text-[#003087]">{selected.name}</h3>
                  <p className="text-sm text-muted-foreground mt-1">{selected.description}</p>
                </div>
                <Button
                  className="bg-[#003087] text-white"
                  onClick={() => handleLaunch(selected)}
                  disabled={launching}
                >
                  <Play className="w-4 h-4 mr-2" />
                  {launching ? 'Launching…' : 'Launch'}
                </Button>
              </div>

              {launchError && (
                <div className="mb-4 text-sm text-[#E31E24] bg-[#E31E24]/5 border border-[#E31E24]/20 rounded-lg px-3 py-2">
                  {launchError}
                </div>
              )}

              {/* Steps */}
              {selected.steps?.length > 0 && (
                <div className="mb-4">
                  <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-2">Steps</p>
                  <ol className="space-y-2">
                    {selected.steps.map((step, i) => (
                      <li key={i} className="flex items-center gap-3 text-sm">
                        <span className="w-5 h-5 rounded-full bg-[#003087]/10 text-[#003087] text-xs flex items-center justify-center font-semibold flex-shrink-0">
                          {i + 1}
                        </span>
                        <span className="text-gray-700">{step}</span>
                        {i < selected.steps.length - 1 && (
                          <ChevronRight className="w-3 h-3 text-muted-foreground ml-auto" />
                        )}
                      </li>
                    ))}
                  </ol>
                </div>
              )}

              {/* Agents */}
              {selected.agents?.length > 0 && (
                <div>
                  <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-2">Agents Involved</p>
                  <div className="flex flex-wrap gap-2">
                    {selected.agents.map((agent) => (
                      <span
                        key={agent}
                        className={`px-2 py-1 rounded-full text-xs font-medium ${agentColor[agent] ?? 'bg-gray-100 text-gray-700'}`}
                      >
                        {agent.replace('Agent', '')}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="bg-white border border-gray-200 rounded-xl p-12 shadow-sm text-center text-muted-foreground">
              <Cpu className="w-10 h-10 mx-auto mb-3 opacity-20" />
              <p className="text-sm">Select a workflow to see its steps and agents</p>
            </div>
          )}

          {/* Running jobs */}
          {runningJobs.length > 0 && (
            <div>
              <h2 className="text-base font-semibold text-[#003087] mb-3 flex items-center gap-2">
                <BarChart2 className="w-4 h-4" /> Recent Runs
              </h2>
              <div className="space-y-3">
                {runningJobs.map((job) => (
                  <div
                    key={job.task_id}
                    className={`flex items-center justify-between p-4 border rounded-xl ${statusColor[job.status] ?? ''}`}
                  >
                    <div className="flex items-center gap-3">
                      {statusIcon[job.status]}
                      <div>
                        <p className="text-sm font-medium">{job.workflow_type ?? 'Workflow'}</p>
                        <p className="text-xs opacity-70">{job.task_id.slice(0, 12)}…</p>
                      </div>
                    </div>
                    <Badge variant="outline" className="capitalize border-current">
                      {job.status}
                    </Badge>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
