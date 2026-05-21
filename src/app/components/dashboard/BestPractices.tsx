import {
  BookOpen, CheckCircle2, AlertTriangle, Shield, FileText,
  Users, BarChart3, ChevronDown, ChevronRight, Search,
  CheckSquare, Square, RotateCcw, Award, X,
} from 'lucide-react';
import { Card } from '../ui/card';
import { Badge } from '../ui/badge';
import { Button } from '../ui/button';
import { Input } from '../ui/input';
import { useState, useMemo, useEffect } from 'react';

interface Practice {
  text: string;
  priority: 'critical' | 'high' | 'standard';
  tool?: string;
}

interface Category {
  id: string;
  title: string;
  color: string;
  icon: any;
  practices: Practice[];
}

const CATEGORIES: Category[] = [
  {
    id: 'planning',
    title: 'Audit Planning',
    color: '#003087',
    icon: BarChart3,
    practices: [
      { text: 'Align audit objectives with the organisation\'s risk register and strategic priorities.', priority: 'critical' },
      { text: 'Use PreRat to complete a pre-audit risk assessment before finalising audit scope.', priority: 'critical', tool: 'PreRat' },
      { text: 'Define clear success criteria, KPIs, and deliverables during the planning phase.', priority: 'high' },
      { text: 'Confirm access requirements — systems, data, personnel — before fieldwork begins.', priority: 'high' },
      { text: 'Brief the auditee department on scope and timeline at least 2 weeks before start.', priority: 'standard' },
      { text: 'Document the audit mandate and obtain Audit Head sign-off on the audit plan.', priority: 'critical' },
      { text: 'Review prior audit findings for this area to identify repeat issues.', priority: 'high' },
    ],
  },
  {
    id: 'evidence',
    title: 'Evidence & Documentation',
    color: '#00A651',
    icon: FileText,
    practices: [
      { text: 'Upload all supporting evidence to ADERM — never store audit files on local drives.', priority: 'critical', tool: 'ADERM' },
      { text: 'Tag every piece of evidence to the specific finding it supports in the Evidence Vault.', priority: 'critical', tool: 'AURA' },
      { text: 'Ensure every finding has at least one piece of objective, independently verifiable evidence.', priority: 'critical' },
      { text: 'Use descriptive filenames including the audit code, date, and document type.', priority: 'high' },
      { text: 'Version-control report drafts in ADERM; never overwrite a previously shared draft.', priority: 'high', tool: 'ADERM' },
      { text: 'Retain all working papers for a minimum of 7 years per retention policy.', priority: 'standard' },
      { text: 'Obtain and retain management representations for key assertions in writing.', priority: 'high' },
    ],
  },
  {
    id: 'fieldwork',
    title: 'Fieldwork Standards',
    color: '#D4AF37',
    icon: Shield,
    practices: [
      { text: 'Document testing procedures in sufficient detail for a qualified peer to reproduce the work.', priority: 'critical' },
      { text: 'Rate each control as: Effective, Partially Effective, or Ineffective — with written justification.', priority: 'critical' },
      { text: 'Raise potential findings verbally with the auditee as soon as identified; do not surprise at report stage.', priority: 'high' },
      { text: 'Log all findings in AURA as they are identified — not in bulk at the end of fieldwork.', priority: 'high', tool: 'AURA' },
      { text: 'Maintain professional scepticism; corroborate management explanations with independent evidence.', priority: 'critical' },
      { text: 'Test a representative sample — document the sampling methodology and rationale.', priority: 'high' },
      { text: 'Record all significant management interviews with notes filed in ADERM.', priority: 'standard', tool: 'ADERM' },
    ],
  },
  {
    id: 'reporting',
    title: 'Reporting',
    color: '#E31E24',
    icon: FileText,
    practices: [
      { text: 'Use only approved templates from the Report Templates library — do not create ad-hoc formats.', priority: 'critical', tool: 'AURA' },
      { text: 'Structure every finding using: Condition → Criteria → Cause → Effect.', priority: 'critical' },
      { text: 'Risk-rate findings as Critical, High, Medium, or Low using the standardised rating matrix.', priority: 'critical' },
      { text: 'Allow a minimum 5 working days for management response on draft reports.', priority: 'high' },
      { text: 'The final report must be approved by the Audit Head before distribution to any stakeholder.', priority: 'critical' },
      { text: 'Use AURA\'s AI to generate an executive summary draft — always review before submitting.', priority: 'standard', tool: 'AURA' },
      { text: 'Record all report comments and revisions in AURA\'s approval workflow — no offline email reviews.', priority: 'high', tool: 'AURA' },
    ],
  },
  {
    id: 'remediation',
    title: 'Finding Remediation',
    color: '#6C757D',
    icon: CheckCircle2,
    practices: [
      { text: 'Every finding must have a named owner, agreed action plan, and a target remediation date.', priority: 'critical' },
      { text: 'Schedule follow-up reviews in AURA at the agreed target date — do not rely on memory.', priority: 'high', tool: 'AURA' },
      { text: 'Verify evidence of closure independently; do not simply accept management\'s word.', priority: 'critical' },
      { text: 'Re-open findings if the remediation is inadequate — document the re-opening rationale.', priority: 'high' },
      { text: 'Escalate overdue critical and high findings to the Audit Head within 5 working days of target date.', priority: 'critical' },
      { text: 'Update the finding status in AURA immediately after each follow-up interaction.', priority: 'standard', tool: 'AURA' },
    ],
  },
  {
    id: 'collaboration',
    title: 'Team Collaboration',
    color: '#003087',
    icon: Users,
    practices: [
      { text: 'Update your audit task status in AURA daily during active fieldwork phases.', priority: 'high', tool: 'AURA' },
      { text: 'Escalate blockers to the Audit Head within 24 hours of identification.', priority: 'critical' },
      { text: 'Use AURA\'s comment feature on reports for peer review — avoid separate email threads.', priority: 'standard', tool: 'AURA' },
      { text: 'Log lessons learned in the audit findings record for future reference by the team.', priority: 'standard' },
      { text: 'Check the team availability panel before assigning urgent tasks or scheduling meetings.', priority: 'standard', tool: 'AURA' },
      { text: 'Conduct a brief post-audit debrief to identify process improvements.', priority: 'high' },
    ],
  },
];

const PRIORITY_CONFIG = {
  critical: { label: 'Critical', color: '#E31E24', bg: 'bg-red-50' },
  high: { label: 'High', color: '#D4AF37', bg: 'bg-amber-50' },
  standard: { label: 'Standard', color: '#6C757D', bg: 'bg-gray-50' },
};

const STORAGE_KEY = 'aura_bp_checked';

function loadChecked(): Set<string> {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? new Set(JSON.parse(raw)) : new Set();
  } catch { return new Set(); }
}

function saveChecked(set: Set<string>) {
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify([...set])); } catch {}
}

function CategorySection({
  cat, checked, onToggle, filterPriority, searchQ,
}: {
  cat: Category;
  checked: Set<string>;
  onToggle: (key: string) => void;
  filterPriority: string;
  searchQ: string;
}) {
  const [open, setOpen] = useState(false);

  const visible = useMemo(() => {
    return cat.practices.filter(p => {
      const matchesPriority = filterPriority === 'all' || p.priority === filterPriority;
      const matchesSearch = !searchQ || p.text.toLowerCase().includes(searchQ.toLowerCase());
      return matchesPriority && matchesSearch;
    });
  }, [cat.practices, filterPriority, searchQ]);

  if (visible.length === 0) return null;

  const checkedCount = visible.filter(p => checked.has(`${cat.id}::${cat.practices.indexOf(p)}`)).length;
  const allChecked = checkedCount === visible.length;

  // Auto-open when searching
  const isOpen = open || !!searchQ;

  return (
    <Card className="overflow-hidden border border-gray-200" id={`section-${cat.id}`}>
      <button
        className="w-full flex items-center justify-between p-4 text-left hover:bg-gray-50 transition-colors"
        onClick={() => setOpen(v => !v)}
      >
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg flex items-center justify-center flex-shrink-0" style={{ backgroundColor: `${cat.color}15` }}>
            <cat.icon className="w-5 h-5" style={{ color: cat.color }} />
          </div>
          <div className="text-left">
            <span className="font-semibold text-[#003087]">{cat.title}</span>
            <div className="flex items-center gap-2 mt-0.5">
              <span className="text-xs text-muted-foreground">{visible.length} practices</span>
              {checkedCount > 0 && (
                <span className="text-xs font-medium" style={{ color: cat.color }}>
                  {checkedCount}/{visible.length} reviewed
                </span>
              )}
            </div>
          </div>
        </div>
        <div className="flex items-center gap-3">
          {/* Mini progress bar */}
          <div className="w-20 h-1.5 bg-gray-200 rounded-full overflow-hidden">
            <div
              className="h-full rounded-full transition-all"
              style={{ width: `${(checkedCount / visible.length) * 100}%`, backgroundColor: cat.color }}
            />
          </div>
          {isOpen
            ? <ChevronDown className="w-4 h-4 text-muted-foreground flex-shrink-0" />
            : <ChevronRight className="w-4 h-4 text-muted-foreground flex-shrink-0" />
          }
        </div>
      </button>

      {isOpen && (
        <div className="px-4 pb-4 space-y-2">
          {visible.map((p, i) => {
            const realIdx = cat.practices.indexOf(p);
            const key = `${cat.id}::${realIdx}`;
            const isChecked = checked.has(key);
            const pConfig = PRIORITY_CONFIG[p.priority];
            return (
              <div
                key={i}
                className={`flex items-start gap-3 p-2.5 rounded-lg cursor-pointer transition-colors group border ${
                  isChecked ? 'border-gray-200 bg-gray-50 opacity-70' : 'border-transparent hover:border-gray-200 hover:bg-gray-50'
                }`}
                onClick={() => onToggle(key)}
              >
                <div className="mt-0.5 flex-shrink-0">
                  {isChecked
                    ? <CheckSquare className="w-4 h-4" style={{ color: cat.color }} />
                    : <Square className="w-4 h-4 text-gray-300 group-hover:text-gray-400" />
                  }
                </div>
                <div className="flex-1 min-w-0">
                  <p className={`text-sm leading-relaxed ${isChecked ? 'line-through text-muted-foreground' : 'text-foreground'}`}>
                    {p.text}
                  </p>
                  <div className="flex items-center gap-2 mt-1.5 flex-wrap">
                    {p.priority !== 'standard' && (
                      <span className="text-xs font-medium px-1.5 py-0.5 rounded" style={{ color: pConfig.color, backgroundColor: `${pConfig.color}15` }}>
                        {pConfig.label}
                      </span>
                    )}
                    {p.tool && (
                      <span className="text-xs text-muted-foreground bg-gray-100 px-1.5 py-0.5 rounded">
                        {p.tool}
                      </span>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </Card>
  );
}

export function BestPractices() {
  const [checked, setChecked] = useState<Set<string>>(loadChecked);
  const [searchQ, setSearchQ] = useState('');
  const [filterPriority, setFilterPriority] = useState('all');

  useEffect(() => { saveChecked(checked); }, [checked]);

  const toggleChecked = (key: string) => {
    setChecked(prev => {
      const next = new Set(prev);
      next.has(key) ? next.delete(key) : next.add(key);
      return next;
    });
  };

  const resetAll = () => {
    if (confirm('Reset all your progress? This cannot be undone.')) {
      setChecked(new Set());
    }
  };

  const totalPractices = CATEGORIES.reduce((sum, c) => sum + c.practices.length, 0);
  const totalChecked = checked.size;
  const pct = Math.round((totalChecked / totalPractices) * 100);

  const filteredCategories = useMemo(() => {
    return CATEGORIES.filter(cat =>
      cat.practices.some(p => {
        const matchesPriority = filterPriority === 'all' || p.priority === filterPriority;
        const matchesSearch = !searchQ || p.text.toLowerCase().includes(searchQ.toLowerCase());
        return matchesPriority && matchesSearch;
      })
    );
  }, [searchQ, filterPriority]);

  return (
    <div className="space-y-6 pb-8">
      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#003087] flex items-center justify-center flex-shrink-0">
            <BookOpen className="w-5 h-5 text-white" />
          </div>
          <div>
            <h2 className="text-2xl font-bold text-[#003087]">Best Practices Library</h2>
            <p className="text-sm text-muted-foreground">IIA-aligned standards for Internal Audit at Ecobank</p>
          </div>
        </div>
        <Button variant="ghost" size="sm" className="gap-1 text-muted-foreground" onClick={resetAll} title="Reset progress">
          <RotateCcw className="w-3.5 h-3.5" />
          Reset
        </Button>
      </div>

      {/* Progress tracker */}
      <Card className="p-4 border border-[#003087]/20 bg-gradient-to-r from-[#003087]/5 to-[#00A651]/5">
        <div className="flex items-center justify-between mb-2">
          <div className="flex items-center gap-2">
            <Award className="w-4 h-4 text-[#D4AF37]" />
            <span className="text-sm font-semibold text-[#003087]">Your Progress</span>
          </div>
          <span className="text-sm font-bold text-[#003087]">{totalChecked} / {totalPractices} reviewed ({pct}%)</span>
        </div>
        <div className="w-full h-2 bg-gray-200 rounded-full overflow-hidden">
          <div
            className="h-full rounded-full transition-all duration-500"
            style={{ width: `${pct}%`, backgroundColor: pct === 100 ? '#00A651' : '#003087' }}
          />
        </div>
        <p className="text-xs text-muted-foreground mt-2">
          Tick practices you have reviewed. Progress is saved in your browser.
        </p>
      </Card>

      {/* IIA reminder */}
      <Card className="p-3 border-l-4 border-l-[#D4AF37] bg-amber-50">
        <div className="flex items-start gap-2.5">
          <AlertTriangle className="w-4 h-4 text-[#D4AF37] mt-0.5 flex-shrink-0" />
          <p className="text-xs text-amber-800 leading-relaxed">
            <strong>Mandatory:</strong> These practices align with IIA Standards and Ecobank's Internal Audit methodology. Items marked <span className="font-semibold text-[#E31E24]">Critical</span> are non-negotiable. Deviations require written approval from the Audit Head.
          </p>
        </div>
      </Card>

      {/* Search + filter row */}
      <div className="flex gap-3 items-center flex-wrap">
        <div className="relative flex-1 min-w-48">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
          <Input
            placeholder="Search practices…"
            value={searchQ}
            onChange={e => setSearchQ(e.target.value)}
            className="pl-9"
          />
          {searchQ && (
            <button onClick={() => setSearchQ('')} className="absolute right-3 top-1/2 -translate-y-1/2">
              <X className="w-3.5 h-3.5 text-muted-foreground hover:text-gray-600" />
            </button>
          )}
        </div>
        <div className="flex gap-1.5">
          {(['all', 'critical', 'high', 'standard'] as const).map(p => (
            <button
              key={p}
              onClick={() => setFilterPriority(p)}
              className={`px-3 py-1.5 rounded-full text-xs font-medium transition-all border ${
                filterPriority === p
                  ? 'bg-[#003087] text-white border-[#003087]'
                  : 'bg-white text-muted-foreground border-gray-200 hover:border-gray-400'
              }`}
            >
              {p === 'all' ? 'All' : PRIORITY_CONFIG[p].label}
            </button>
          ))}
        </div>
      </div>

      {/* Jump nav */}
      <div className="flex flex-wrap gap-2">
        {CATEGORIES.map(cat => {
          const catChecked = cat.practices.filter((_, i) => checked.has(`${cat.id}::${i}`)).length;
          return (
            <button
              key={cat.id}
              onClick={() => document.getElementById(`section-${cat.id}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' })}
              className="flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border transition-all hover:shadow-sm"
              style={{ borderColor: cat.color, color: cat.color, backgroundColor: `${cat.color}08` }}
            >
              <span>{cat.title}</span>
              {catChecked > 0 && (
                <span className="w-4 h-4 rounded-full text-white text-[10px] flex items-center justify-center font-bold" style={{ backgroundColor: cat.color }}>
                  {catChecked}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* Categories */}
      {filteredCategories.length === 0 ? (
        <Card className="p-8 text-center border-dashed border-gray-300">
          <p className="text-sm text-muted-foreground">No practices match your search.</p>
        </Card>
      ) : (
        <div className="space-y-3">
          {filteredCategories.map(cat => (
            <CategorySection
              key={cat.id}
              cat={cat}
              checked={checked}
              onToggle={toggleChecked}
              filterPriority={filterPriority}
              searchQ={searchQ}
            />
          ))}
        </div>
      )}
    </div>
  );
}
