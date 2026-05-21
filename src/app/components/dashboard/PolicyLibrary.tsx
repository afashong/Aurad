import {
  BookOpen,
  Search,
  ExternalLink,
  FileText,
  Shield,
  Scale,
  RefreshCw,
  AlertCircle,
  ChevronRight,
  Filter,
  FolderOpen,
} from 'lucide-react';
import { Card } from '../ui/card';
import { Badge } from '../ui/badge';
import { Button } from '../ui/button';
import { Input } from '../ui/input';
import { useState, useEffect, useCallback } from 'react';
import { aiService } from '../../../services/ai.service';
import type { SearchResult } from '../../../services/ai.service';

const ADERM_URL = import.meta.env.VITE_ADERM_URL || '';

const COLLECTIONS = [
  { id: 'all', label: 'All', color: '#003087' },
  { id: 'audit_policies', label: 'Policies', color: '#003087', icon: FileText },
  { id: 'control_frameworks', label: 'Control Frameworks', color: '#00A651', icon: Shield },
  { id: 'regulations', label: 'Regulations', color: '#D4AF37', icon: Scale },
] as const;

type CollectionId = typeof COLLECTIONS[number]['id'];

const COLLECTION_COLORS: Record<string, string> = {
  audit_policies: '#003087',
  control_frameworks: '#00A651',
  regulations: '#D4AF37',
  audit_procedures: '#6C757D',
};

const COLLECTION_LABELS: Record<string, string> = {
  audit_policies: 'Policy',
  control_frameworks: 'Control Framework',
  regulations: 'Regulation',
  audit_procedures: 'Procedure',
};

function PolicyCard({ item, onOpenAderm }: { item: SearchResult; onOpenAderm: () => void }) {
  const color = COLLECTION_COLORS[item.collection || ''] || '#6C757D';
  const label = COLLECTION_LABELS[item.collection || ''] || item.collection || 'Document';

  return (
    <Card className="p-4 hover:shadow-md transition-all border border-gray-200 flex flex-col gap-3">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-start gap-3">
          <div
            className="w-9 h-9 rounded-lg flex items-center justify-center flex-shrink-0 mt-0.5"
            style={{ backgroundColor: `${color}15` }}
          >
            <FileText className="w-4 h-4" style={{ color }} />
          </div>
          <div className="min-w-0">
            <p className="text-sm font-semibold text-foreground leading-snug line-clamp-2">{item.title}</p>
            <Badge
              variant="outline"
              className="mt-1.5 text-xs"
              style={{ borderColor: color, color, backgroundColor: `${color}10` }}
            >
              {label}
            </Badge>
          </div>
        </div>
        {item.similarity != null && (
          <span className="text-xs text-muted-foreground flex-shrink-0 mt-1">
            {Math.round(item.similarity * 100)}%
          </span>
        )}
      </div>

      {item.excerpt && (
        <p className="text-xs text-muted-foreground leading-relaxed line-clamp-3 pl-12">
          {item.excerpt}
        </p>
      )}

      <div className="flex gap-2 pl-12 mt-auto">
        <Button
          variant="outline"
          size="sm"
          className="text-xs h-7 gap-1"
          onClick={onOpenAderm}
          disabled={!ADERM_URL}
          title={!ADERM_URL ? 'ADERM URL not configured' : 'Open in ADERM'}
        >
          <ExternalLink className="w-3 h-3" />
          Open in ADERM
        </Button>
      </div>
    </Card>
  );
}

export function PolicyLibrary() {
  const [search, setSearch] = useState('');
  const [activeCollection, setActiveCollection] = useState<CollectionId>('all');
  const [results, setResults] = useState<SearchResult[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [hasSearched, setHasSearched] = useState(false);

  const openAderm = useCallback(() => {
    if (ADERM_URL) window.open(ADERM_URL, '_blank', 'noopener,noreferrer');
  }, []);

  const doSearch = useCallback(async (query: string, collection: CollectionId) => {
    setLoading(true);
    setError(null);
    try {
      const collections =
        collection === 'all'
          ? ['audit_policies', 'control_frameworks', 'regulations']
          : [collection];

      const term = query.trim() || 'policy standard procedure control';
      const res = await aiService.search(term, { n_results: 20, collections });
      setResults(res.results.filter(r => r.type === 'document'));
      setHasSearched(true);
    } catch (e: any) {
      setError(e.message || 'Failed to load policies');
      setResults([]);
    } finally {
      setLoading(false);
    }
  }, []);

  // Load on mount
  useEffect(() => {
    doSearch('', 'all');
  }, [doSearch]);

  // Re-search when collection filter changes
  useEffect(() => {
    doSearch(search, activeCollection);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeCollection]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    doSearch(search, activeCollection);
  };

  return (
    <div className="space-y-6 pb-8">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#003087] flex items-center justify-center">
            <BookOpen className="w-5 h-5 text-white" />
          </div>
          <div>
            <h2 className="text-2xl font-bold text-[#003087]">Policy Library</h2>
            <p className="text-sm text-muted-foreground">Browse policies, control frameworks, and regulations</p>
          </div>
        </div>

        {/* ADERM CTA */}
        <Button
          className="gap-2 bg-[#003087] hover:bg-[#003087]/90"
          onClick={openAderm}
          disabled={!ADERM_URL}
          title={!ADERM_URL ? 'ADERM URL not configured' : 'Open full document library in ADERM'}
        >
          <FolderOpen className="w-4 h-4" />
          Open in ADERM
          <ExternalLink className="w-3 h-3" />
        </Button>
      </div>

      {/* ADERM integration note */}
      <Card className="p-3 bg-[#003087]/5 border border-[#003087]/20 flex items-center gap-3">
        <ExternalLink className="w-4 h-4 text-[#003087] flex-shrink-0" />
        <p className="text-xs text-[#003087] leading-relaxed">
          <strong>Source of truth:</strong> All policies are stored and version-controlled in ADERM.
          This view searches the indexed copies. For uploads, approvals, and version history, use ADERM directly.
        </p>
      </Card>

      {/* Search + Filter row */}
      <div className="flex flex-col gap-3">
        <form onSubmit={handleSearch} className="flex gap-2">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
            <Input
              placeholder="Search policies, standards, frameworks…"
              value={search}
              onChange={e => setSearch(e.target.value)}
              className="pl-9"
            />
          </div>
          <Button type="submit" variant="outline" className="gap-1 px-4">
            <Search className="w-4 h-4" />
            Search
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="icon"
            onClick={() => doSearch(search, activeCollection)}
            title="Refresh"
          >
            <RefreshCw className={`w-4 h-4 text-muted-foreground ${loading ? 'animate-spin' : ''}`} />
          </Button>
        </form>

        {/* Collection filter pills */}
        <div className="flex items-center gap-2 flex-wrap">
          <Filter className="w-3.5 h-3.5 text-muted-foreground flex-shrink-0" />
          {COLLECTIONS.map(col => (
            <button
              key={col.id}
              onClick={() => setActiveCollection(col.id)}
              className={`px-3 py-1 rounded-full text-xs font-medium transition-all border ${
                activeCollection === col.id
                  ? 'text-white shadow-sm'
                  : 'bg-white text-muted-foreground hover:border-gray-400'
              }`}
              style={
                activeCollection === col.id
                  ? { backgroundColor: col.color, borderColor: col.color }
                  : { borderColor: '#e5e7eb' }
              }
            >
              {col.label}
            </button>
          ))}
        </div>
      </div>

      {/* Results */}
      {loading && (
        <div className="grid grid-cols-2 gap-4">
          {[...Array(6)].map((_, i) => (
            <Card key={i} className="p-4 animate-pulse">
              <div className="flex gap-3">
                <div className="w-9 h-9 bg-gray-200 rounded-lg flex-shrink-0" />
                <div className="flex-1 space-y-2">
                  <div className="h-4 bg-gray-200 rounded w-3/4" />
                  <div className="h-3 bg-gray-100 rounded w-1/3" />
                </div>
              </div>
              <div className="mt-3 space-y-1.5 pl-12">
                <div className="h-3 bg-gray-100 rounded" />
                <div className="h-3 bg-gray-100 rounded w-5/6" />
              </div>
            </Card>
          ))}
        </div>
      )}

      {!loading && error && (
        <Card className="p-6 border border-red-200 bg-red-50">
          <div className="flex items-start gap-3">
            <AlertCircle className="w-5 h-5 text-red-500 flex-shrink-0 mt-0.5" />
            <div>
              <p className="text-sm font-semibold text-red-700">Could not load policies</p>
              <p className="text-xs text-red-600 mt-1">{error}</p>
              <p className="text-xs text-red-500 mt-2">
                The vector database may be offline. Policies are stored in ADERM — use the button above to access them directly.
              </p>
              <Button variant="outline" size="sm" className="mt-3 gap-1" onClick={openAderm} disabled={!ADERM_URL}>
                <ExternalLink className="w-3 h-3" />
                Open ADERM
              </Button>
            </div>
          </div>
        </Card>
      )}

      {!loading && !error && hasSearched && results.length === 0 && (
        <Card className="p-8 text-center border border-dashed border-gray-300">
          <BookOpen className="w-10 h-10 text-muted-foreground mx-auto mb-3" />
          <p className="text-sm font-semibold text-foreground">No policies found</p>
          <p className="text-xs text-muted-foreground mt-1 mb-4">
            {search ? `No results for "${search}"` : 'No policies have been indexed yet'}
          </p>
          <p className="text-xs text-muted-foreground mb-4">
            Policies are indexed from ADERM. Upload documents in ADERM and ingest them to make them searchable here.
          </p>
          {ADERM_URL && (
            <Button variant="outline" size="sm" className="gap-1" onClick={openAderm}>
              <ExternalLink className="w-3 h-3" />
              Browse ADERM
            </Button>
          )}
        </Card>
      )}

      {!loading && !error && results.length > 0 && (
        <>
          <div className="flex items-center justify-between">
            <p className="text-xs text-muted-foreground">
              {results.length} {results.length === 1 ? 'result' : 'results'}
              {search && ` for "${search}"`}
            </p>
            {ADERM_URL && (
              <button
                onClick={openAderm}
                className="text-xs text-[#003087] hover:underline flex items-center gap-1"
              >
                View all in ADERM
                <ChevronRight className="w-3 h-3" />
              </button>
            )}
          </div>

          <div className="grid grid-cols-2 gap-4">
            {results.map(item => (
              <PolicyCard key={item.id} item={item} onOpenAderm={openAderm} />
            ))}
          </div>
        </>
      )}

      {/* ADERM not configured warning */}
      {!ADERM_URL && (
        <Card className="p-3 bg-amber-50 border border-amber-200">
          <p className="text-xs text-amber-700">
            <strong>ADERM not configured.</strong> Set <code className="bg-amber-100 px-1 rounded">VITE_ADERM_URL</code> in your <code className="bg-amber-100 px-1 rounded">.env</code> file to enable ADERM integration.
          </p>
        </Card>
      )}
    </div>
  );
}
