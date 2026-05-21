import { useState, useEffect, useRef } from 'react';
import {
  Search, Sparkles, FileText, ClipboardList, AlertTriangle,
  Clock, X, Loader2, ChevronRight, Filter, BookOpen
} from 'lucide-react';
import { Card } from '../ui/card';
import { Button } from '../ui/button';
import { Badge } from '../ui/badge';
import { aiService, type SearchResult, type QueryResponse } from '../../../services/ai.service';

// ─── Suggested example queries ───────────────────────────────────────────────
const SUGGESTIONS = [
  'Find all high-risk access control findings from 2024',
  'Which audits are overdue or approaching deadline?',
  'Show critical findings in retail banking audits',
  'What ISO 27001 controls had gaps last quarter?',
  'List unresolved findings assigned to fieldwork phase',
  'Summarise PCI-DSS compliance posture',
];

const COLLECTIONS = [
  { value: '', label: 'All collections' },
  { value: 'audit_policies', label: 'Audit Policies' },
  { value: 'audit_procedures', label: 'Procedures' },
  { value: 'past_audits', label: 'Past Audits' },
  { value: 'evidence_library', label: 'Evidence Library' },
  { value: 'control_frameworks', label: 'Control Frameworks' },
  { value: 'regulations', label: 'Regulations' },
];

const TYPE_FILTERS = [
  { value: 'all', label: 'All' },
  { value: 'audit', label: 'Audits' },
  { value: 'finding', label: 'Findings' },
  { value: 'document', label: 'Documents' },
];

const SEVERITY_COLOR: Record<string, string> = {
  critical: 'text-[#E31E24]',
  high: 'text-[#E31E24]',
  medium: 'text-[#D4AF37]',
  low: 'text-[#00A651]',
};

const HISTORY_KEY = 'aura_search_history';
const MAX_HISTORY = 8;

function loadHistory(): string[] {
  try { return JSON.parse(localStorage.getItem(HISTORY_KEY) || '[]'); } catch { return []; }
}
function saveToHistory(q: string) {
  const h = loadHistory().filter(x => x !== q);
  h.unshift(q);
  localStorage.setItem(HISTORY_KEY, JSON.stringify(h.slice(0, MAX_HISTORY)));
}
function clearHistory() {
  localStorage.removeItem(HISTORY_KEY);
}

// ─── Component ────────────────────────────────────────────────────────────────
export function NaturalLanguageSearch() {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<SearchResult[]>([]);
  const [answer, setAnswer] = useState<QueryResponse | null>(null);
  const [searching, setSearching] = useState(false);
  const [synthesising, setSynthesising] = useState(false);
  const [typeFilter, setTypeFilter] = useState('all');
  const [collection, setCollection] = useState('');
  const [history, setHistory] = useState<string[]>(loadHistory);
  const [hasSearched, setHasSearched] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const init = sessionStorage.getItem('aura_search_init');
    if (init) {
      sessionStorage.removeItem('aura_search_init');
      setQuery(init);
      runSearch(init);
      runAsk(init);
    } else {
      inputRef.current?.focus();
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const runSearch = async (q: string) => {
    if (!q.trim()) return;
    setSearching(true);
    setAnswer(null);
    setHasSearched(true);
    saveToHistory(q);
    setHistory(loadHistory());
    try {
      const opts: { n_results: number; collections?: string[] } = { n_results: 10 };
      if (collection) opts.collections = [collection];
      const res = await aiService.search(q, opts);
      setResults(res.results);
    } catch {
      setResults([]);
    } finally {
      setSearching(false);
    }
  };

  const runAsk = async (q: string) => {
    if (!q.trim()) return;
    setSynthesising(true);
    setAnswer(null);
    if (!hasSearched) { setHasSearched(true); saveToHistory(q); setHistory(loadHistory()); }
    try {
      const res = await aiService.query(q, undefined, { n_results: 8 });
      setAnswer(res);
    } catch (e: any) {
      setAnswer({ answer: `Error: ${e.message}`, sources: [], context_used: [] });
    } finally {
      setSynthesising(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    runSearch(query);
    runAsk(query);
  };

  const pick = (q: string) => {
    setQuery(q);
    runSearch(q);
    runAsk(q);
  };

  const reset = () => {
    setQuery('');
    setResults([]);
    setAnswer(null);
    setHasSearched(false);
    inputRef.current?.focus();
  };

  const filtered = typeFilter === 'all' ? results : results.filter(r => r.type === typeFilter);

  const grouped = {
    audit: filtered.filter(r => r.type === 'audit'),
    finding: filtered.filter(r => r.type === 'finding'),
    document: filtered.filter(r => r.type === 'document'),
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center gap-3">
        <Search className="w-6 h-6 text-[#003087]" />
        <h2 className="text-xl font-semibold text-[#003087]">Natural Language Search</h2>
      </div>

      {/* Search form */}
      <Card className="p-6 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="relative">
            <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-muted-foreground pointer-events-none" />
            <input
              ref={inputRef}
              type="text"
              value={query}
              onChange={e => setQuery(e.target.value)}
              placeholder="Find all high-risk access control findings from 2024…"
              className="w-full pl-12 pr-12 py-3 border border-gray-200 rounded-xl text-sm focus:outline-none focus:border-[#003087] focus:ring-2 focus:ring-[#003087]/10 bg-white/80"
            />
            {query && (
              <button type="button" onClick={reset}
                className="absolute right-4 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground">
                <X className="w-4 h-4" />
              </button>
            )}
          </div>

          {/* Filters row */}
          <div className="flex flex-wrap gap-3 items-center">
            <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <Filter className="w-3.5 h-3.5" />
              <span>Filter:</span>
            </div>
            <div className="flex gap-1.5 flex-wrap">
              {TYPE_FILTERS.map(f => (
                <button key={f.value} type="button"
                  onClick={() => setTypeFilter(f.value)}
                  className={`px-3 py-1 rounded-full text-xs font-medium border transition-colors ${
                    typeFilter === f.value
                      ? 'bg-[#003087] text-white border-[#003087]'
                      : 'border-gray-200 text-muted-foreground hover:border-[#003087] hover:text-[#003087]'
                  }`}>
                  {f.label}
                </button>
              ))}
            </div>
            <select
              value={collection}
              onChange={e => setCollection(e.target.value)}
              className="text-xs border border-gray-200 rounded-lg px-2 py-1 focus:outline-none focus:border-[#003087] bg-white"
            >
              {COLLECTIONS.map(c => <option key={c.value} value={c.value}>{c.label}</option>)}
            </select>
            <div className="ml-auto flex gap-2">
              <Button type="submit" className="bg-[#003087] hover:bg-[#003087]/90 h-8 text-xs px-4"
                disabled={!query.trim() || searching}>
                {searching ? <Loader2 className="w-3 h-3 mr-1 animate-spin" /> : <Search className="w-3 h-3 mr-1" />}
                Search
              </Button>
            </div>
          </div>
        </form>
      </Card>

      {/* Initial state — suggestions + history */}
      {!hasSearched && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {/* Suggested queries */}
          <Card className="p-5 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
            <div className="flex items-center gap-2 mb-3">
              <Sparkles className="w-4 h-4 text-[#D4AF37]" />
              <h3 className="text-sm font-semibold text-[#003087]">Try asking…</h3>
            </div>
            <div className="space-y-1.5">
              {SUGGESTIONS.map((s, i) => (
                <button key={i} onClick={() => pick(s)}
                  className="w-full text-left px-3 py-2 rounded-lg text-sm text-foreground hover:bg-[#003087]/5 hover:text-[#003087] transition-colors flex items-center gap-2 group">
                  <ChevronRight className="w-3 h-3 text-muted-foreground group-hover:text-[#003087] flex-shrink-0" />
                  {s}
                </button>
              ))}
            </div>
          </Card>

          {/* Search history */}
          <Card className="p-5 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2">
                <Clock className="w-4 h-4 text-muted-foreground" />
                <h3 className="text-sm font-semibold text-[#003087]">Recent searches</h3>
              </div>
              {history.length > 0 && (
                <button onClick={() => { clearHistory(); setHistory([]); }}
                  className="text-xs text-muted-foreground hover:text-[#E31E24]">
                  Clear
                </button>
              )}
            </div>
            {history.length === 0 ? (
              <p className="text-sm text-muted-foreground italic">No recent searches</p>
            ) : (
              <div className="space-y-1.5">
                {history.map((h, i) => (
                  <button key={i} onClick={() => pick(h)}
                    className="w-full text-left px-3 py-2 rounded-lg text-sm text-foreground hover:bg-[#003087]/5 hover:text-[#003087] transition-colors flex items-center gap-2 group">
                    <Clock className="w-3 h-3 text-muted-foreground group-hover:text-[#003087] flex-shrink-0" />
                    <span className="truncate">{h}</span>
                  </button>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}

      {/* Results + AI synthesis */}
      {hasSearched && (
        <div className="space-y-6">
          {/* AI Synthesis */}
          <Card className="p-6 bg-gradient-to-br from-[#003087]/5 to-[#00A651]/5 border border-[#003087]/20">
            <div className="flex items-center gap-2 mb-3">
              <Sparkles className="w-4 h-4 text-[#D4AF37]" />
              <h3 className="text-sm font-semibold text-[#003087]">AURA Analysis</h3>
              {synthesising && <Loader2 className="w-3.5 h-3.5 animate-spin text-[#003087]" />}
            </div>

            {synthesising && !answer && (
              <div className="flex items-center gap-3 py-4">
                <div className="flex gap-1">
                  {[0, 1, 2].map(i => (
                    <div key={i} className="w-2 h-2 bg-[#003087] rounded-full animate-bounce"
                      style={{ animationDelay: `${i * 0.15}s` }} />
                  ))}
                </div>
                <span className="text-sm text-muted-foreground">Reasoning across your audit corpus…</span>
              </div>
            )}

            {answer && (
              <div className="space-y-4">
                <p className="text-sm text-foreground leading-relaxed whitespace-pre-wrap">{answer.answer}</p>
                {answer.sources?.length > 0 && (
                  <div className="border-t border-[#003087]/10 pt-3">
                    <p className="text-xs font-semibold text-muted-foreground mb-2">Sources used</p>
                    <div className="flex flex-wrap gap-2">
                      {answer.sources.slice(0, 6).map((s, i) => (
                        <div key={i} className="flex items-center gap-1.5 px-2 py-1 bg-white/60 rounded-lg text-xs text-muted-foreground border border-[#003087]/10">
                          <BookOpen className="w-3 h-3 text-[#003087]" />
                          <span className="truncate max-w-[180px]">
                            {s.metadata?.title || s.metadata?.collection || s.id}
                          </span>
                          {s.similarity != null && (
                            <span className="text-[#00A651] font-medium">{Math.round(s.similarity * 100)}%</span>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </Card>

          {/* Raw results */}
          {searching ? (
            <div className="flex items-center justify-center py-10 gap-3">
              <Loader2 className="w-5 h-5 animate-spin text-[#003087]" />
              <span className="text-sm text-muted-foreground">Searching across audits, findings, and documents…</span>
            </div>
          ) : filtered.length === 0 ? (
            <p className="text-sm text-muted-foreground text-center py-6">
              No {typeFilter === 'all' ? '' : typeFilter + ' '}results found for "{query}"
            </p>
          ) : (
            <div className="space-y-4">
              <p className="text-xs text-muted-foreground">
                {filtered.length} result{filtered.length !== 1 ? 's' : ''} for "{query}"
              </p>

              {/* Audits */}
              {grouped.audit.length > 0 && (
                <div className="space-y-2">
                  <h4 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider flex items-center gap-1.5">
                    <ClipboardList className="w-3.5 h-3.5" /> Audits ({grouped.audit.length})
                  </h4>
                  {grouped.audit.map(r => (
                    <Card key={r.id} className="p-4 bg-white/70 backdrop-blur-xl border border-white/30 hover:border-[#003087]/30 transition-colors cursor-pointer">
                      <div className="flex items-start justify-between gap-3">
                        <div className="flex-1 min-w-0">
                          <p className="text-sm font-medium text-foreground">{r.title}</p>
                          <p className="text-xs text-muted-foreground mt-0.5">{r.code} · {r.status}</p>
                        </div>
                        {r.riskLevel && (
                          <Badge variant="outline"
                            className={`text-xs shrink-0 ${SEVERITY_COLOR[r.riskLevel] || ''}`}>
                            {r.riskLevel}
                          </Badge>
                        )}
                      </div>
                    </Card>
                  ))}
                </div>
              )}

              {/* Findings */}
              {grouped.finding.length > 0 && (
                <div className="space-y-2">
                  <h4 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider flex items-center gap-1.5">
                    <AlertTriangle className="w-3.5 h-3.5" /> Findings ({grouped.finding.length})
                  </h4>
                  {grouped.finding.map(r => (
                    <Card key={r.id} className="p-4 bg-white/70 backdrop-blur-xl border border-white/30 hover:border-[#003087]/30 transition-colors cursor-pointer">
                      <div className="flex items-start gap-3">
                        <AlertTriangle className={`w-4 h-4 mt-0.5 shrink-0 ${SEVERITY_COLOR[r.severity || ''] || 'text-gray-400'}`} />
                        <div className="flex-1 min-w-0">
                          <p className="text-sm font-medium text-foreground">{r.title}</p>
                          <p className="text-xs text-muted-foreground mt-0.5 capitalize">
                            {r.severity} severity · {r.status?.replace(/_/g, ' ')}
                          </p>
                        </div>
                      </div>
                    </Card>
                  ))}
                </div>
              )}

              {/* Documents */}
              {grouped.document.length > 0 && (
                <div className="space-y-2">
                  <h4 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider flex items-center gap-1.5">
                    <FileText className="w-3.5 h-3.5" /> Documents ({grouped.document.length})
                  </h4>
                  {grouped.document.map((r, i) => (
                    <Card key={r.id || i} className="p-4 bg-white/70 backdrop-blur-xl border border-white/30 hover:border-[#003087]/30 transition-colors cursor-pointer">
                      <div className="flex items-start gap-3">
                        <FileText className="w-4 h-4 mt-0.5 text-muted-foreground shrink-0" />
                        <div className="flex-1 min-w-0">
                          <div className="flex items-start justify-between gap-2">
                            <p className="text-sm font-medium text-foreground">{r.title}</p>
                            {r.similarity != null && (
                              <span className="text-xs text-[#00A651] font-medium shrink-0">
                                {Math.round(r.similarity * 100)}% match
                              </span>
                            )}
                          </div>
                          {r.excerpt && (
                            <p className="text-xs text-muted-foreground mt-1 line-clamp-2">{r.excerpt}</p>
                          )}
                          <p className="text-xs text-muted-foreground mt-1 capitalize">
                            {r.collection?.replace(/_/g, ' ')}
                          </p>
                        </div>
                      </div>
                    </Card>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
