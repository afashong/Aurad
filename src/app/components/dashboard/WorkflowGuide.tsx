import {
  Workflow, CheckCircle2, Lightbulb, Zap, GitBranch,
  Clock, Users, FileText, ChevronDown, ChevronRight,
  AlertCircle, ExternalLink, Cpu, Timer, User, UserCheck,
} from 'lucide-react';
import { Card } from '../ui/card';
import { Badge } from '../ui/badge';
import { useState } from 'react';

type Role = 'Auditor' | 'Audit Head' | 'Super Admin' | 'Both';
type Tool = 'AURA' | 'ADERM' | 'PreRat' | 'ARat' | 'Email' | null;

interface Step {
  label: string;
  desc: string;
  role: Role;
  tool: Tool;
  duration: string;
  aiTip?: string;
}

interface WorkflowDef {
  id: string;
  title: string;
  subtitle: string;
  color: string;
  icon: any;
  category: string;
  steps: Step[];
}

const TOOL_COLORS: Record<string, string> = {
  AURA: '#003087',
  ADERM: '#00A651',
  PreRat: '#D4AF37',
  ARat: '#6C757D',
  Email: '#E31E24',
};

const WORKFLOWS: WorkflowDef[] = [
  {
    id: 'audit-initiation',
    title: 'Audit Initiation',
    subtitle: 'From risk identification to approved audit plan',
    color: '#003087',
    icon: GitBranch,
    category: 'Planning',
    steps: [
      {
        label: 'Risk Identification',
        desc: 'Identify the area for audit from the ARat annual risk register or ad-hoc request.',
        role: 'Audit Head',
        tool: 'ARat',
        duration: '1–2 days',
        aiTip: 'ARat automatically surfaces high-risk areas from the annual assessment.',
      },
      {
        label: 'Pre-Audit Risk Assessment',
        desc: 'Complete a PreRat risk assessment to determine scope, depth, and priorities for the audit.',
        role: 'Auditor',
        tool: 'PreRat',
        duration: '1–3 days',
        aiTip: 'PreRat uses AI to suggest risk factors based on historical findings in this area.',
      },
      {
        label: 'Audit Plan Sign-off',
        desc: 'Audit Head reviews and approves the audit plan, scope, timeline, and team assignment.',
        role: 'Audit Head',
        tool: 'AURA',
        duration: '1 day',
      },
      {
        label: 'Auditee Notification',
        desc: 'Formally notify the auditee department with the audit scope, timeline, and data requirements.',
        role: 'Audit Head',
        tool: 'Email',
        duration: '1 day',
      },
      {
        label: 'Kickoff Meeting',
        desc: 'Hold an opening meeting with auditee management. Confirm access and document requests.',
        role: 'Both',
        tool: null,
        duration: '1–2 hours',
      },
    ],
  },
  {
    id: 'fieldwork',
    title: 'Fieldwork & Evidence Collection',
    subtitle: 'Testing controls and gathering objective evidence',
    color: '#00A651',
    icon: FileText,
    category: 'Fieldwork',
    steps: [
      {
        label: 'Control Walkthroughs',
        desc: 'Document the control environment through process walkthroughs and system demos.',
        role: 'Auditor',
        tool: 'AURA',
        duration: '2–5 days',
      },
      {
        label: 'Control Testing',
        desc: 'Execute tests of controls per the approved audit program. Document method, sample, and results.',
        role: 'Auditor',
        tool: 'AURA',
        duration: '5–15 days',
        aiTip: 'AURA\'s AI agents can classify evidence and pre-flag anomalies in data extracts.',
      },
      {
        label: 'Evidence Upload',
        desc: 'Upload all supporting evidence to ADERM tagged to the relevant audit code and finding.',
        role: 'Auditor',
        tool: 'ADERM',
        duration: 'Ongoing',
      },
      {
        label: 'Findings Logging',
        desc: 'Log draft findings in AURA with risk rating, control gap narrative, and evidence links.',
        role: 'Auditor',
        tool: 'AURA',
        duration: 'Ongoing',
        aiTip: 'Use AURA\'s AI to suggest risk ratings based on similar historical findings.',
      },
      {
        label: 'Preliminary Discussion',
        desc: 'Discuss draft findings verbally with auditee management before the formal report.',
        role: 'Both',
        tool: null,
        duration: '1–2 days',
      },
      {
        label: 'Fieldwork Closure',
        desc: 'Obtain Audit Head review of working papers. Close fieldwork phase in AURA.',
        role: 'Audit Head',
        tool: 'AURA',
        duration: '1–2 days',
      },
    ],
  },
  {
    id: 'reporting',
    title: 'Report Generation & Approval',
    subtitle: 'From draft to final signed-off report',
    color: '#D4AF37',
    icon: CheckCircle2,
    category: 'Reporting',
    steps: [
      {
        label: 'Draft Report',
        desc: 'Select an approved template in Report Templates and use AI to pre-fill the executive summary and findings.',
        role: 'Auditor',
        tool: 'AURA',
        duration: '2–4 days',
        aiTip: 'AURA\'s Report Generator can draft executive summaries and synthesise findings automatically.',
      },
      {
        label: 'Internal Review',
        desc: 'Audit Head reviews the draft, adds comments in AURA\'s approval workflow.',
        role: 'Audit Head',
        tool: 'AURA',
        duration: '2–3 days',
      },
      {
        label: 'Revise Draft',
        desc: 'Auditor addresses all Audit Head comments and updates the report version in ADERM.',
        role: 'Auditor',
        tool: 'ADERM',
        duration: '1–2 days',
      },
      {
        label: 'Management Draft',
        desc: 'Issue draft report to auditee management for formal response. Allow minimum 5 working days.',
        role: 'Audit Head',
        tool: 'Email',
        duration: '5 business days',
      },
      {
        label: 'Incorporate Responses',
        desc: 'Add management responses to each finding. Update action plans and target dates.',
        role: 'Auditor',
        tool: 'AURA',
        duration: '1–2 days',
      },
      {
        label: 'Final Approval & Issue',
        desc: 'Audit Head approves final report in AURA. Distribute to stakeholders and archive in ADERM.',
        role: 'Audit Head',
        tool: 'AURA',
        duration: '1 day',
      },
    ],
  },
  {
    id: 'remediation',
    title: 'Finding Remediation Tracking',
    subtitle: 'Monitoring action plans through to verified closure',
    color: '#E31E24',
    icon: Clock,
    category: 'Remediation',
    steps: [
      {
        label: 'Action Plan Recording',
        desc: 'Management submits formal action plan with named owner, steps, and target completion date.',
        role: 'Auditor',
        tool: 'AURA',
        duration: '2–3 days',
      },
      {
        label: 'Progress Monitoring',
        desc: 'Track action plan progress at regular intervals. Escalate if no movement within 30 days.',
        role: 'Auditor',
        tool: 'AURA',
        duration: 'Ongoing',
        aiTip: 'AURA automatically flags overdue findings and can send reminder notifications.',
      },
      {
        label: 'Evidence of Closure',
        desc: 'Management uploads evidence of remediation to ADERM. Auditor reviews independently.',
        role: 'Auditor',
        tool: 'ADERM',
        duration: '1–2 days',
      },
      {
        label: 'Verification Testing',
        desc: 'Where required, auditor re-tests the control to confirm the fix is effective.',
        role: 'Auditor',
        tool: 'AURA',
        duration: '1–3 days',
      },
      {
        label: 'Close Finding',
        desc: 'Audit Head approves closure. Finding status updated to Closed in AURA. Stakeholders notified.',
        role: 'Audit Head',
        tool: 'AURA',
        duration: '1 day',
      },
    ],
  },
  {
    id: 'annual-risk',
    title: 'Annual Audit Planning',
    subtitle: 'Building the risk-based annual audit plan',
    color: '#6C757D',
    icon: Workflow,
    category: 'Planning',
    steps: [
      {
        label: 'Universe Update',
        desc: 'Update the audit universe with new business units, systems, and regulatory changes.',
        role: 'Audit Head',
        tool: 'ARat',
        duration: '3–5 days',
      },
      {
        label: 'Annual Risk Assessment',
        desc: 'Complete the ARat risk scoring for all audit universe items. Involve department heads.',
        role: 'Both',
        tool: 'ARat',
        duration: '2–4 weeks',
        aiTip: 'ARat uses AI to suggest risk scores based on industry benchmarks and prior audit history.',
      },
      {
        label: 'Resource Planning',
        desc: 'Map available audit days to the prioritised risk register. Build the audit calendar.',
        role: 'Audit Head',
        tool: 'AURA',
        duration: '3–5 days',
      },
      {
        label: 'Audit Committee Approval',
        desc: 'Present the annual audit plan to the Audit Committee. Use the Audit Committee Report template.',
        role: 'Audit Head',
        tool: 'AURA',
        duration: '1–2 days',
      },
      {
        label: 'Communicate Plan',
        desc: 'Notify all affected departments of the upcoming audit schedule for the year.',
        role: 'Audit Head',
        tool: 'Email',
        duration: '1 day',
      },
    ],
  },
  {
    id: 'ai-assisted',
    title: 'AI-Assisted Audit Workflow',
    subtitle: 'Maximising AURA\'s AI for faster, smarter audits',
    color: '#D4AF37',
    icon: Cpu,
    category: 'AI & Automation',
    steps: [
      {
        label: 'Upload Source Documents',
        desc: 'Upload policies, procedures, and prior reports to ADERM. Ingest them into AURA\'s RAG system.',
        role: 'Auditor',
        tool: 'ADERM',
        duration: '1–2 hours',
        aiTip: 'The Document Classifier agent automatically tags and categorises uploaded files.',
      },
      {
        label: 'AI Risk Flagging',
        desc: 'Ask AURA to identify high-risk areas using the "Ask AURA" search bar before fieldwork.',
        role: 'Auditor',
        tool: 'AURA',
        duration: '30 minutes',
        aiTip: 'Type: "What are the highest risk areas in [Department] based on prior findings?"',
      },
      {
        label: 'Intelligent Evidence Review',
        desc: 'Let the Evidence Synthesiser agent process uploaded data files to flag anomalies.',
        role: 'Auditor',
        tool: 'AURA',
        duration: '1–4 hours',
        aiTip: 'Agents run in the background — check the Active Agents panel for status.',
      },
      {
        label: 'AI Report Drafting',
        desc: 'Use Generate Report to let AI draft the executive summary and findings narrative.',
        role: 'Auditor',
        tool: 'AURA',
        duration: '30–60 minutes',
        aiTip: 'Review all AI-generated content carefully. AI drafts are a starting point, not final output.',
      },
      {
        label: 'Compliance Scoring',
        desc: 'Review the Compliance Score dashboard to see overall audit coverage and gaps.',
        role: 'Audit Head',
        tool: 'AURA',
        duration: '15–30 minutes',
        aiTip: 'The Compliance Score updates automatically as findings are raised and closed.',
      },
    ],
  },
];

const CATEGORIES = ['All', 'Planning', 'Fieldwork', 'Reporting', 'Remediation', 'AI & Automation'];

function RolePill({ role }: { role: Role }) {
  const config: Record<Role, { icon: any; color: string }> = {
    Auditor: { icon: User, color: '#003087' },
    'Audit Head': { icon: UserCheck, color: '#00A651' },
    'Super Admin': { icon: UserCheck, color: '#6C757D' },
    Both: { icon: Users, color: '#D4AF37' },
  };
  const c = config[role];
  return (
    <span className="flex items-center gap-1 text-xs px-2 py-0.5 rounded-full" style={{ backgroundColor: `${c.color}15`, color: c.color }}>
      <c.icon className="w-3 h-3" />
      {role}
    </span>
  );
}

function ToolPill({ tool }: { tool: Tool }) {
  if (!tool) return null;
  const color = TOOL_COLORS[tool] || '#6C757D';
  return (
    <span className="flex items-center gap-1 text-xs px-2 py-0.5 rounded-full bg-gray-100 text-gray-600">
      {color && <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: color }} />}
      {tool}
    </span>
  );
}

function WorkflowCard({ wf }: { wf: WorkflowDef }) {
  const [open, setOpen] = useState(false);

  return (
    <Card className="overflow-hidden border-2 border-gray-200 hover:border-gray-300 transition-all">
      <button
        className="w-full flex items-center justify-between p-4 text-left hover:bg-gray-50 transition-colors"
        onClick={() => setOpen(v => !v)}
      >
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg flex items-center justify-center flex-shrink-0" style={{ backgroundColor: `${wf.color}15` }}>
            <wf.icon className="w-5 h-5" style={{ color: wf.color }} />
          </div>
          <div className="text-left">
            <p className="font-semibold text-[#003087]">{wf.title}</p>
            <p className="text-xs text-muted-foreground mt-0.5">{wf.subtitle}</p>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <Badge variant="outline" className="text-xs" style={{ borderColor: wf.color, color: wf.color }}>
            {wf.steps.length} steps
          </Badge>
          {open
            ? <ChevronDown className="w-4 h-4 text-muted-foreground flex-shrink-0" />
            : <ChevronRight className="w-4 h-4 text-muted-foreground flex-shrink-0" />
          }
        </div>
      </button>

      {open && (
        <div className="border-t border-gray-100">
          {/* Horizontal step indicator */}
          <div className="px-4 pt-4 pb-2 flex items-center gap-0 overflow-x-auto">
            {wf.steps.map((step, i) => (
              <div key={i} className="flex items-center flex-shrink-0">
                <div
                  className="w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold text-white flex-shrink-0"
                  style={{ backgroundColor: wf.color }}
                  title={step.label}
                >
                  {i + 1}
                </div>
                {i < wf.steps.length - 1 && (
                  <div className="w-8 h-0.5 mx-0.5" style={{ backgroundColor: `${wf.color}30` }} />
                )}
              </div>
            ))}
          </div>

          {/* Steps */}
          <div className="px-4 pb-4 space-y-3 mt-1">
            {wf.steps.map((step, i) => (
              <div key={i} className="flex gap-3">
                <div className="flex flex-col items-center flex-shrink-0">
                  <div
                    className="w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold text-white flex-shrink-0"
                    style={{ backgroundColor: wf.color }}
                  >
                    {i + 1}
                  </div>
                  {i < wf.steps.length - 1 && (
                    <div className="w-0.5 flex-1 min-h-4 mt-1" style={{ backgroundColor: `${wf.color}25` }} />
                  )}
                </div>
                <div className="flex-1 pb-2">
                  <p className="text-sm font-semibold text-foreground">{step.label}</p>
                  <p className="text-xs text-muted-foreground mt-0.5 leading-relaxed">{step.desc}</p>
                  <div className="flex items-center gap-2 mt-2 flex-wrap">
                    <RolePill role={step.role} />
                    <ToolPill tool={step.tool} />
                    <span className="flex items-center gap-1 text-xs text-muted-foreground">
                      <Timer className="w-3 h-3" />
                      {step.duration}
                    </span>
                  </div>
                  {step.aiTip && (
                    <div className="mt-2 p-2 bg-[#D4AF37]/10 rounded-lg border border-[#D4AF37]/20 flex items-start gap-2">
                      <Zap className="w-3.5 h-3.5 text-[#D4AF37] flex-shrink-0 mt-0.5" />
                      <p className="text-xs text-amber-800 leading-relaxed">{step.aiTip}</p>
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </Card>
  );
}

const TIPS = [
  { icon: Zap, title: 'AI Agents Run in Background', desc: 'Start evidence classification while you continue fieldwork. Check the Active Agents panel for real-time status.' },
  { icon: GitBranch, title: 'Start in PreRat', desc: 'Always complete a PreRat risk assessment before initiating an audit in AURA. It shapes your scope and time budget.' },
  { icon: Lightbulb, title: 'Approved Templates Only', desc: 'Never free-form a report. Select from Report Templates — they pre-populate your audit data and ensure consistency.' },
  { icon: ExternalLink, title: 'Tools Work Together', desc: 'ARat → PreRat → AURA → ADERM is the intended flow. Each handoff reduces rework in the next stage.' },
];

export function WorkflowGuide() {
  const [activeCategory, setActiveCategory] = useState('All');

  const filtered = activeCategory === 'All'
    ? WORKFLOWS
    : WORKFLOWS.filter(wf => wf.category === activeCategory);

  return (
    <div className="space-y-6 pb-8">
      {/* Header */}
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-xl bg-[#003087] flex items-center justify-center flex-shrink-0">
          <Workflow className="w-5 h-5 text-white" />
        </div>
        <div>
          <h2 className="text-2xl font-bold text-[#003087]">Workflow Automation Guide</h2>
          <p className="text-sm text-muted-foreground">Step-by-step playbooks for every stage of the audit lifecycle</p>
        </div>
      </div>

      {/* Tips grid */}
      <div className="grid grid-cols-2 gap-3">
        {TIPS.map((tip, i) => (
          <Card key={i} className="p-3 bg-gradient-to-br from-[#003087]/5 to-[#00A651]/5 border border-[#003087]/10">
            <div className="flex items-start gap-3">
              <div className="w-7 h-7 rounded-lg bg-[#003087]/10 flex items-center justify-center flex-shrink-0">
                <tip.icon className="w-3.5 h-3.5 text-[#003087]" />
              </div>
              <div>
                <p className="text-xs font-semibold text-[#003087]">{tip.title}</p>
                <p className="text-xs text-muted-foreground mt-0.5 leading-relaxed">{tip.desc}</p>
              </div>
            </div>
          </Card>
        ))}
      </div>

      {/* Tool legend */}
      <div className="flex items-center gap-3 flex-wrap text-xs text-muted-foreground">
        <span className="font-medium text-foreground">Tool legend:</span>
        {Object.entries(TOOL_COLORS).map(([tool, color]) => (
          <span key={tool} className="flex items-center gap-1">
            <span className="w-2 h-2 rounded-full" style={{ backgroundColor: color }} />
            {tool}
          </span>
        ))}
      </div>

      {/* Category filter */}
      <div className="flex items-center gap-2 flex-wrap">
        {CATEGORIES.map(cat => (
          <button
            key={cat}
            onClick={() => setActiveCategory(cat)}
            className={`px-3 py-1.5 rounded-full text-xs font-medium transition-all border ${
              activeCategory === cat
                ? 'bg-[#003087] text-white border-[#003087]'
                : 'bg-white text-muted-foreground border-gray-200 hover:border-gray-400'
            }`}
          >
            {cat}
            {cat !== 'All' && (
              <span className="ml-1.5 opacity-60">
                {WORKFLOWS.filter(w => w.category === cat).length}
              </span>
            )}
          </button>
        ))}
      </div>

      {/* Workflow cards */}
      <div className="space-y-3">
        {filtered.map(wf => <WorkflowCard key={wf.id} wf={wf} />)}
      </div>

      {/* Disclaimer */}
      <Card className="p-3 bg-blue-50 border border-blue-200">
        <div className="flex items-start gap-2">
          <AlertCircle className="w-4 h-4 text-blue-600 flex-shrink-0 mt-0.5" />
          <p className="text-xs text-blue-700 leading-relaxed">
            These workflows are guidelines based on IIA Standards and Ecobank methodology. Adapt steps to your specific audit context. Consult your Audit Head for deviations.
          </p>
        </div>
      </Card>
    </div>
  );
}
