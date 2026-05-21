import {
  HelpCircle, BookOpen, Keyboard, ChevronDown, ChevronRight,
  Search, Sparkles, FileText, Shield, Users, Zap, AlertCircle,
  GraduationCap, Rocket, ThumbsUp, ThumbsDown, X, ExternalLink,
} from 'lucide-react';
import { Card } from '../ui/card';
import { Badge } from '../ui/badge';
import { Input } from '../ui/input';
import { Button } from '../ui/button';
import { useState, useMemo, useRef } from 'react';

interface FaqItem {
  q: string;
  a: string;
  tags?: string[];
}

interface FaqSection {
  id: string;
  category: string;
  color: string;
  icon: any;
  items: FaqItem[];
}

const FAQ_SECTIONS: FaqSection[] = [
  {
    id: 'getting-started',
    category: 'Getting Started',
    color: '#003087',
    icon: Rocket,
    items: [
      {
        q: 'How do I log in to AURA?',
        a: 'Use your Ecobank Active Directory credentials — the same username and password as your Windows login and email. AURA authenticates via the corporate AD. In the development environment, use the mock credentials provided by your system administrator.',
        tags: ['login', 'credentials', 'access'],
      },
      {
        q: 'What are the different user roles in AURA?',
        a: 'AURA has three roles:\n• Auditor — creates and manages their own audits, logs findings, uploads evidence, generates reports, and submits them for approval.\n• Audit Head — all Auditor permissions plus: approves/rejects reports, manages team members, views all audits, and accesses the compliance dashboard.\n• Super Admin — full system access including agent configuration, model management, user administration, and system health monitoring.',
        tags: ['roles', 'permissions', 'auditor', 'audit head', 'admin'],
      },
      {
        q: 'How do I set up two-factor authentication (2FA)?',
        a: 'Navigate to your profile dropdown (top right) → Security & 2FA. You can enrol using:\n• TOTP app (Google Authenticator, Authy, Microsoft Authenticator)\n• SMS OTP\n\n2FA is mandatory for Audit Head and Super Admin roles. Auditors are strongly encouraged to enable it.',
        tags: ['2fa', 'security', 'authentication', 'totp'],
      },
      {
        q: 'What browsers does AURA support?',
        a: 'AURA is tested and supported on:\n• Google Chrome (v100+)\n• Microsoft Edge (v100+)\n• Mozilla Firefox (v98+)\nSafari is not officially supported. Internet Explorer is not supported.',
        tags: ['browser', 'compatibility', 'requirements'],
      },
      {
        q: 'I forgot my password. What do I do?',
        a: 'AURA uses your Ecobank Active Directory password. Password resets must go through IT Helpdesk — AURA cannot reset AD passwords. Contact IT Helpdesk at helpdesk@ecobank.com or ext. 0000.',
        tags: ['password', 'reset', 'helpdesk'],
      },
    ],
  },
  {
    id: 'audits-findings',
    category: 'Audits & Findings',
    color: '#00A651',
    icon: FileText,
    items: [
      {
        q: 'How do I create a new audit?',
        a: 'From the Dashboard, click the "New Audit" button (top right of the center column). Fill in:\n• Audit name and auto-generated code\n• Audit type (Operational, IT, Financial, Compliance, etc.)\n• Department and risk level\n• Scope and objectives\n• Start date, target completion date\n• Assigned auditor\n\nThe Audit Head must approve the plan before fieldwork begins.',
        tags: ['create', 'audit', 'new'],
      },
      {
        q: 'What is the difference between a Finding and a Compliance issue?',
        a: 'Findings are specific, evidenced observations from fieldwork that indicate a control gap or process failure. Each finding has: severity, status, root cause, recommendation, and linked evidence.\n\nCompliance issues are tracked in the Compliance Score view and aggregate findings against specific regulatory requirements or control frameworks (e.g., ISO 27001, COSO, BASEL III).',
        tags: ['finding', 'compliance', 'difference'],
      },
      {
        q: 'How do I log a finding?',
        a: 'In the Findings Tracker (via top navigation), click "+ New Finding". You will need:\n• Finding title and description\n• Audit it belongs to\n• Severity (Critical, High, Medium, Low)\n• Root cause analysis\n• Recommendation\n• Supporting evidence (link from Evidence Vault)\n\nFindings can also be raised directly from within an open audit.',
        tags: ['finding', 'log', 'create', 'severity'],
      },
      {
        q: 'How do I close a finding?',
        a: 'In the Findings Tracker, open the finding and click "Resolve". You must:\n1. Attach evidence of remediation from ADERM\n2. Confirm the action plan was executed\n3. Submit for Audit Head approval\n\nThe Audit Head reviews and approves closure. Only then does the finding status change to "Closed".',
        tags: ['finding', 'close', 'resolve', 'remediation'],
      },
      {
        q: 'Can I export findings to Excel or CSV?',
        a: 'Yes. In the Findings Tracker, use the export button (top-right of the findings list). This exports a CSV with all visible findings including: title, severity, status, assigned audit, dates, and evidence references. Apply filters before exporting to narrow the export.',
        tags: ['export', 'csv', 'excel', 'findings'],
      },
      {
        q: 'What do the finding severity levels mean?',
        a: 'AURA uses four severity levels:\n• Critical — immediate risk to the organisation; must be escalated to Audit Committee.\n• High — significant control gap requiring prompt remediation (< 60 days).\n• Medium — moderate risk; remediation within 90 days.\n• Low — minor issue or observation; remediation within 180 days.\n\nThese align with Ecobank\'s Risk Appetite Statement and IIA Standards.',
        tags: ['severity', 'critical', 'high', 'medium', 'low', 'rating'],
      },
    ],
  },
  {
    id: 'documents-reports',
    category: 'Documents & Reports',
    color: '#D4AF37',
    icon: BookOpen,
    items: [
      {
        q: 'Where do I upload audit evidence?',
        a: 'For quick uploads: use the Documents section in AURA (top navigation).\n\nFor full document management: open ADERM from the Quick Launch panel. ADERM provides version control, access permissions, retention policies, and evidence tagging. Evidence uploaded in ADERM is automatically indexed and searchable in AURA\'s Evidence Vault.',
        tags: ['upload', 'evidence', 'ADERM', 'documents'],
      },
      {
        q: 'How do I generate a report?',
        a: '1. Navigate to the Reports section or open Report Templates from Quick Launch.\n2. Select an approved template for your audit type.\n3. Click "Use Template" → the Generate Report dialog opens.\n4. Select the audit — AURA pre-fills the report structure with your findings and audit data.\n5. Review and edit the AI-generated executive summary.\n6. Submit for Audit Head approval.',
        tags: ['report', 'generate', 'template', 'create'],
      },
      {
        q: 'What report templates are available?',
        a: 'AURA provides 8 approved templates:\n• Executive Summary Report\n• Detailed Audit Report\n• IT Systems Audit Report\n• Compliance Audit Report\n• Management Letter\n• Risk Assessment Summary\n• Follow-up Audit Report\n• Audit Committee Report\n\nAll templates are available in the Report Templates section via Quick Launch.',
        tags: ['templates', 'report types', 'available'],
      },
      {
        q: 'How do I export a report to PDF or Word?',
        a: 'In the Reports section, click the export button on any report card. Choose PDF or DOCX format. The file downloads directly to your browser. Only approved or submitted reports can be exported — draft reports cannot be exported until they are submitted.',
        tags: ['export', 'pdf', 'word', 'docx', 'download'],
      },
      {
        q: 'Why can\'t I approve a report?',
        a: 'Report approval is restricted to Audit Head and Super Admin roles. If you are an Auditor, you can submit reports for approval but cannot approve them. If you are an Audit Head and cannot see the approval button, check that the report status is "Submitted" — only submitted reports can be approved.',
        tags: ['approve', 'report', 'permissions', 'submit'],
      },
    ],
  },
  {
    id: 'ai-agents',
    category: 'AI & Agents',
    color: '#6C757D',
    icon: Zap,
    items: [
      {
        q: 'What can AURA\'s AI do for me?',
        a: 'AURA\'s AI capabilities include:\n• Natural language search — ask questions in plain English about your audit history, policies, and findings.\n• Document classification — automatically tags and categorises uploaded documents.\n• Risk flagging — identifies high-risk patterns in your findings.\n• Report drafting — generates executive summaries and findings narratives.\n• Evidence synthesis — processes data extracts and flags anomalies.\n• Compliance scoring — tracks coverage against control frameworks.',
        tags: ['AI', 'agents', 'capabilities', 'features'],
      },
      {
        q: 'How do I ask AURA a question?',
        a: 'Use the "Ask AURA anything…" search bar at the top of every page. Type in plain English and press Enter.\n\nAURA will:\n1. Search your indexed documents, findings, and audit history.\n2. Generate an AI answer with source citations.\n3. Show you the source documents used.\n\nYou can also ask questions directly in the AI Chat panel.',
        tags: ['ask', 'query', 'search', 'chat'],
      },
      {
        q: 'What are the AI agents and what do they do?',
        a: 'AURA runs five background AI agents:\n• Risk Analyzer — continuously analyses findings for risk patterns.\n• Compliance Checker — monitors control coverage against frameworks.\n• Document Classifier — categorises and tags new document uploads.\n• Evidence Synthesiser — processes evidence files and flags anomalies.\n• Report Generator — assists with report drafting and summarisation.\n\nView their status in the Active Agents panel on the dashboard.',
        tags: ['agents', 'background', 'automated'],
      },
      {
        q: 'Why is an AI agent showing as "processing" for a long time?',
        a: 'Background agents can take time depending on document volume. Normal processing times:\n• Document classification: 1–5 minutes per batch\n• Risk analysis: 5–15 minutes for a full audit\n• Evidence synthesis on large files: up to 30 minutes\n\nIf an agent has been processing for more than 1 hour, contact your Super Admin who can restart it from the System Administration panel.',
        tags: ['agent', 'stuck', 'processing', 'slow', 'restart'],
      },
      {
        q: 'Is AI-generated content reviewed before it goes into reports?',
        a: 'Yes — always. AURA\'s AI generates draft content only. No AI output is automatically added to a final report without human review. You must explicitly review and approve AI-drafted sections before submitting a report. Treat AI suggestions as a starting point, not a finished product.',
        tags: ['AI', 'review', 'accuracy', 'trust', 'responsibility'],
      },
    ],
  },
  {
    id: 'external-apps',
    category: 'External Applications',
    color: '#E31E24',
    icon: ExternalLink,
    items: [
      {
        q: 'What is ADERM and when do I use it?',
        a: 'ADERM (Audit Document & Evidence Repository Manager) is a separate web application for managing all audit-related documents. Use ADERM for:\n• Uploading and version-controlling documents\n• Managing access permissions per document\n• Tagging evidence to audits and findings\n• Document retention and archival\n• Generating document activity reports\n\nLaunch ADERM from the Quick Launch panel on the dashboard.',
        tags: ['ADERM', 'documents', 'evidence', 'external'],
      },
      {
        q: 'What is PreRat and when do I use it?',
        a: 'PreRat (Pre-Risk Assessment Tool) is used before initiating a formal audit. It allows auditors to:\n• Score the inherent risk of an audit area\n• Define preliminary audit scope based on risk scores\n• Identify key risk factors to focus testing on\n• Feed risk context into AURA when creating the audit\n\nAlways complete a PreRat assessment before creating an audit in AURA. Launch from the Quick Launch panel.',
        tags: ['PreRat', 'risk assessment', 'planning', 'external'],
      },
      {
        q: 'What is ARat and when do I use it?',
        a: 'ARat (Annual Risk Assessment Tool) is used for organisation-wide risk assessment and audit planning. It:\n• Maintains the audit universe\n• Scores risk across all business units annually\n• Generates the risk-prioritised audit plan\n• Tracks audit coverage over multi-year horizons\n\nARat is primarily used by Audit Heads during the annual planning cycle. Launch from the Quick Launch panel.',
        tags: ['ARat', 'annual', 'planning', 'risk', 'external'],
      },
      {
        q: 'Can I deep-link from AURA to specific documents in ADERM?',
        a: 'Currently AURA links to the ADERM home page. When you click "Open in ADERM" from the Policy Library or Evidence Vault, it opens ADERM in a new tab. Use ADERM\'s built-in search to locate the specific document. Deep-linking to specific ADERM documents is planned for a future release.',
        tags: ['ADERM', 'deep link', 'navigate', 'future'],
      },
    ],
  },
  {
    id: 'admin-system',
    category: 'Administration',
    color: '#6C757D',
    icon: Users,
    items: [
      {
        q: 'How do I add a new user to AURA?',
        a: 'Only Super Admins can add users. Navigate to System → User Management → Add User. Provide:\n• Username (must match the AD username)\n• Email address\n• Role (Auditor, Audit Head, Super Admin)\n• Department\n\nIn production, AURA creates the account and the user authenticates via Active Directory.',
        tags: ['user', 'add', 'admin', 'onboarding'],
      },
      {
        q: 'How do I configure AI agents and models?',
        a: 'Only Super Admins can configure agents and AI models. Navigate to System → AI Agents or System → AI Models. You can:\n• Enable/disable specific agents\n• Adjust processing parameters\n• Switch between AI model tiers (Tier 1: Fast/Lightweight, Tier 2: Balanced, Tier 3: Complex Tasks)\n• View agent performance logs',
        tags: ['agents', 'models', 'configure', 'super admin', 'system'],
      },
      {
        q: 'What does the System Health panel show?',
        a: 'The System Health panel (visible to Super Admins) shows:\n• Backend API status\n• Database connectivity and sync time\n• Vector DB (Qdrant) status and embedding count\n• Ollama AI model server status\n• Active workflow count\n• Real-time WebSocket connection status',
        tags: ['system health', 'monitoring', 'status', 'admin'],
      },
    ],
  },
];

const SHORTCUTS = [
  { keys: ['Ctrl', 'K'], desc: 'Focus "Ask AURA" global search bar' },
  { keys: ['Enter'], desc: 'Submit AI query from search bar' },
  { keys: ['Esc'], desc: 'Close dialogs, dropdowns, and search results' },
  { keys: ['Ctrl', 'N'], desc: 'New Audit (when on Dashboard)' },
];

function highlightText(text: string, query: string) {
  if (!query.trim()) return <>{text}</>;
  const regex = new RegExp(`(${query.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'gi');
  const parts = text.split(regex);
  return (
    <>
      {parts.map((part, i) =>
        regex.test(part) ? (
          <mark key={i} className="bg-yellow-200 text-yellow-900 rounded px-0.5">{part}</mark>
        ) : (
          <span key={i}>{part}</span>
        )
      )}
    </>
  );
}

function FaqItem({ item, color, query }: { item: FaqItem; color: string; query: string }) {
  const [open, setOpen] = useState(false);
  const [helpful, setHelpful] = useState<boolean | null>(null);

  // Auto-open when there's a search match
  const shouldOpen = open || (!!query && (
    item.q.toLowerCase().includes(query.toLowerCase()) ||
    item.a.toLowerCase().includes(query.toLowerCase())
  ));

  return (
    <Card className="overflow-hidden border border-gray-200">
      <button
        className="w-full flex items-start justify-between gap-3 p-3.5 text-left hover:bg-gray-50 transition-colors"
        onClick={() => setOpen(v => !v)}
      >
        <div className="flex items-start gap-2.5 flex-1 min-w-0">
          <HelpCircle className="w-4 h-4 mt-0.5 flex-shrink-0" style={{ color }} />
          <span className="text-sm font-medium text-foreground leading-snug">
            {highlightText(item.q, query)}
          </span>
        </div>
        {shouldOpen
          ? <ChevronDown className="w-4 h-4 text-muted-foreground flex-shrink-0 mt-0.5" />
          : <ChevronRight className="w-4 h-4 text-muted-foreground flex-shrink-0 mt-0.5" />
        }
      </button>

      {shouldOpen && (
        <div className="px-4 pb-3 pt-0">
          <div className="pl-6">
            <p className="text-sm text-muted-foreground leading-relaxed whitespace-pre-line">
              {highlightText(item.a, query)}
            </p>
            {item.tags && item.tags.length > 0 && (
              <div className="flex flex-wrap gap-1 mt-2">
                {item.tags.map((t, i) => (
                  <span key={i} className="text-xs text-muted-foreground bg-gray-100 px-1.5 py-0.5 rounded">#{t}</span>
                ))}
              </div>
            )}
            {/* Helpful feedback */}
            {helpful === null ? (
              <div className="flex items-center gap-2 mt-3">
                <span className="text-xs text-muted-foreground">Was this helpful?</span>
                <button
                  onClick={(e) => { e.stopPropagation(); setHelpful(true); }}
                  className="p-1 rounded hover:bg-green-50 transition-colors"
                >
                  <ThumbsUp className="w-3.5 h-3.5 text-muted-foreground hover:text-green-600" />
                </button>
                <button
                  onClick={(e) => { e.stopPropagation(); setHelpful(false); }}
                  className="p-1 rounded hover:bg-red-50 transition-colors"
                >
                  <ThumbsDown className="w-3.5 h-3.5 text-muted-foreground hover:text-red-500" />
                </button>
              </div>
            ) : (
              <p className="text-xs text-muted-foreground mt-3">
                {helpful ? '✓ Thanks for your feedback!' : '✗ Sorry this wasn\'t helpful. Contact support for more assistance.'}
              </p>
            )}
          </div>
        </div>
      )}
    </Card>
  );
}

function FaqSection({ sec, query }: { sec: FaqSection; query: string }) {
  const visibleItems = useMemo(() => {
    if (!query.trim()) return sec.items;
    const q = query.toLowerCase();
    return sec.items.filter(item =>
      item.q.toLowerCase().includes(q) ||
      item.a.toLowerCase().includes(q) ||
      item.tags?.some(t => t.includes(q))
    );
  }, [sec.items, query]);

  if (visibleItems.length === 0) return null;

  return (
    <div id={`faq-${sec.id}`}>
      <div className="flex items-center gap-2 mb-3">
        <div className="w-7 h-7 rounded-lg flex items-center justify-center" style={{ backgroundColor: `${sec.color}15` }}>
          <sec.icon className="w-3.5 h-3.5" style={{ color: sec.color }} />
        </div>
        <Badge variant="outline" style={{ borderColor: sec.color, color: sec.color, backgroundColor: `${sec.color}10` }}>
          {sec.category}
        </Badge>
        <span className="text-xs text-muted-foreground">{visibleItems.length} questions</span>
      </div>
      <div className="space-y-2">
        {visibleItems.map((item, i) => (
          <FaqItem key={i} item={item} color={sec.color} query={query} />
        ))}
      </div>
    </div>
  );
}

export function DocsAndFaq() {
  const [search, setSearch] = useState('');
  const [activeSection, setActiveSection] = useState<string | null>(null);
  const searchRef = useRef<HTMLInputElement>(null);

  const totalMatches = useMemo(() => {
    if (!search.trim()) return null;
    const q = search.toLowerCase();
    return FAQ_SECTIONS.reduce((sum, sec) =>
      sum + sec.items.filter(item =>
        item.q.toLowerCase().includes(q) ||
        item.a.toLowerCase().includes(q) ||
        item.tags?.some(t => t.includes(q))
      ).length, 0
    );
  }, [search]);

  const visibleSections = useMemo(() => {
    if (!activeSection && !search) return FAQ_SECTIONS;
    if (activeSection && !search) return FAQ_SECTIONS.filter(s => s.id === activeSection);
    return FAQ_SECTIONS;
  }, [activeSection, search]);

  const scrollTo = (id: string) => {
    setActiveSection(id);
    setTimeout(() => {
      document.getElementById(`faq-${id}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 50);
  };

  return (
    <div className="space-y-6 pb-8">
      {/* Header */}
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-xl bg-[#003087] flex items-center justify-center flex-shrink-0">
          <GraduationCap className="w-5 h-5 text-white" />
        </div>
        <div>
          <h2 className="text-2xl font-bold text-[#003087]">Documentation & FAQ</h2>
          <p className="text-sm text-muted-foreground">Complete user guide and reference for AURA</p>
        </div>
        <Badge variant="outline" className="ml-auto text-xs">v1.0</Badge>
      </div>

      {/* Quick nav cards */}
      <div className="grid grid-cols-3 gap-3">
        {[
          { icon: Rocket, label: 'Getting Started', id: 'getting-started', color: '#003087' },
          { icon: Zap, label: 'AI & Agents', id: 'ai-agents', color: '#D4AF37' },
          { icon: Shield, label: 'Security & 2FA', id: 'getting-started', color: '#00A651' },
          { icon: FileText, label: 'Reports', id: 'documents-reports', color: '#D4AF37' },
          { icon: ExternalLink, label: 'External Apps', id: 'external-apps', color: '#E31E24' },
          { icon: Users, label: 'Administration', id: 'admin-system', color: '#6C757D' },
        ].map((item, i) => (
          <Card
            key={i}
            className="p-3 flex flex-col items-center gap-1.5 cursor-pointer hover:shadow-md transition-all border border-gray-200 text-center"
            onClick={() => { setSearch(''); scrollTo(item.id); }}
          >
            <div className="w-7 h-7 rounded-lg flex items-center justify-center" style={{ backgroundColor: `${item.color}15` }}>
              <item.icon className="w-3.5 h-3.5" style={{ color: item.color }} />
            </div>
            <span className="text-xs font-medium text-foreground leading-tight">{item.label}</span>
          </Card>
        ))}
      </div>

      {/* Search */}
      <div className="relative">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
        <Input
          ref={searchRef}
          placeholder="Search documentation and FAQ…"
          value={search}
          onChange={e => { setSearch(e.target.value); setActiveSection(null); }}
          className="pl-9 pr-9"
        />
        {search && (
          <button onClick={() => setSearch('')} className="absolute right-3 top-1/2 -translate-y-1/2">
            <X className="w-3.5 h-3.5 text-muted-foreground hover:text-gray-600" />
          </button>
        )}
      </div>

      {/* Search results count */}
      {search && (
        <p className="text-xs text-muted-foreground -mt-2">
          {totalMatches === 0
            ? `No results for "${search}"`
            : `${totalMatches} result${totalMatches !== 1 ? 's' : ''} for "${search}"`
          }
        </p>
      )}

      {/* Section filter pills */}
      {!search && (
        <div className="flex items-center gap-2 flex-wrap">
          <button
            onClick={() => setActiveSection(null)}
            className={`px-3 py-1 rounded-full text-xs font-medium border transition-all ${
              activeSection === null
                ? 'bg-[#003087] text-white border-[#003087]'
                : 'bg-white text-muted-foreground border-gray-200 hover:border-gray-400'
            }`}
          >
            All sections
          </button>
          {FAQ_SECTIONS.map(sec => (
            <button
              key={sec.id}
              onClick={() => scrollTo(sec.id)}
              className={`px-3 py-1 rounded-full text-xs font-medium border transition-all ${
                activeSection === sec.id
                  ? 'text-white border-transparent'
                  : 'bg-white text-muted-foreground border-gray-200 hover:border-gray-400'
              }`}
              style={activeSection === sec.id ? { backgroundColor: sec.color, borderColor: sec.color } : {}}
            >
              {sec.category}
            </button>
          ))}
        </div>
      )}

      {/* FAQ Sections */}
      {totalMatches === 0 && search ? (
        <Card className="p-8 text-center border-dashed border-gray-300">
          <AlertCircle className="w-8 h-8 text-muted-foreground mx-auto mb-2" />
          <p className="text-sm text-muted-foreground">No results for "{search}"</p>
          <p className="text-xs text-muted-foreground mt-1 mb-3">Try different keywords or browse sections below.</p>
          <Button variant="outline" size="sm" onClick={() => setSearch('')}>Clear search</Button>
        </Card>
      ) : (
        <div className="space-y-8">
          {visibleSections.map((sec) => (
            <FaqSection key={sec.id} sec={sec} query={search} />
          ))}
        </div>
      )}

      {/* Keyboard shortcuts */}
      {!search && !activeSection && (
        <Card className="p-4 bg-gradient-to-br from-[#003087]/5 to-[#00A651]/5 border border-[#003087]/10">
          <div className="flex items-center gap-2 mb-4">
            <Keyboard className="w-4 h-4 text-[#003087]" />
            <h4 className="text-sm font-semibold text-[#003087]">Keyboard Shortcuts</h4>
          </div>
          <div className="space-y-2.5">
            {SHORTCUTS.map((sc, i) => (
              <div key={i} className="flex items-center justify-between">
                <span className="text-sm text-muted-foreground">{sc.desc}</span>
                <div className="flex gap-1">
                  {sc.keys.map((k, j) => (
                    <kbd key={j} className="px-2 py-0.5 text-xs bg-white border border-gray-200 rounded shadow-sm font-mono text-foreground">{k}</kbd>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* Support footer */}
      <Card className="p-4 bg-blue-50 border border-blue-200">
        <div className="flex items-start gap-3">
          <HelpCircle className="w-4 h-4 text-blue-600 flex-shrink-0 mt-0.5" />
          <div>
            <p className="text-sm font-semibold text-blue-800">Need more help?</p>
            <p className="text-xs text-blue-700 mt-1 leading-relaxed">
              Contact the AURA support team at <strong>support@ecobank.com</strong> or use the <strong>Contact Support</strong> button in the Learning & Support panel on the left sidebar.
            </p>
          </div>
        </div>
      </Card>
    </div>
  );
}
