import {
  Lock,
  Search,
  ExternalLink,
  FileText,
  Image,
  Table2,
  FileSpreadsheet,
  FileCode,
  RefreshCw,
  AlertCircle,
  Filter,
  FolderOpen,
  Shield,
  ChevronRight,
  Tag,
  Sparkles,
  CheckCircle2,
  Clock,
  ToggleLeft,
  ToggleRight,
  XCircle,
} from 'lucide-react';
import { Card } from '../ui/card';
import { Badge } from '../ui/badge';
import { Button } from '../ui/button';
import { Input } from '../ui/input';
import { useState, useEffect, useCallback } from 'react';
import { aiService } from '../../../services/ai.service';
import { auditService } from '../../../services/audit.service';
import { api } from '../../../services';
import type { SearchResult } from '../../../services/ai.service';
import type { Audit } from '../../../services/audit.service';

const ADERM_URL = import.meta.env.VITE_ADERM_URL || '';

// ─── ADERM pending document types ────────────────────────────────────────────

interface AdemrPendingDoc {
  id: string;
  filename: string;
  documentType: string;
  auditId: string;
  source: string;
  status: string;
  createdAt: string;
}

function statusIcon(status: string) {
  if (status === 'parsed') return <CheckCircle2 className="w-3.5 h-3.5 text-[#00A651]" />;
  if (status === 'failed') return <XCircle className="w-3.5 h-3.5 text-[#E31E24]" />;
  return <Clock className="w-3.5 h-3.5 text-amber-500" />;
}

function PendingDocCard({
  doc,
  auditCode,
  onParse,
  parsing,
}: {
  doc: AdemrPendingDoc;
  auditCode?: string;
  onParse: (docId: string) => void;
  parsing: boolean;
}) {
  return (
    <Card className="p-3 border border-amber-200 bg-amber-50 flex items-center justify-between gap-3">
      <div className="flex items-center gap-2 min-w-0">
        {statusIcon(doc.status)}
        <div className="min-w-0">
          <p className="text-xs font-semibold text-foreground truncate">{doc.filename}</p>
          <p className="text-xs text-muted-foreground">
            {auditCode && <span className="font-medium text-[#003087] mr-1">{auditCode}</span>}
            {(doc.documentType || 'document').replace('_', ' ')} · approved from ADERM
          </p>
        </div>
      </div>
      <Button
        size="sm"
        className="h-7 gap-1 bg-[#003087] hover:bg-[#003087]/90 text-xs flex-shrink-0"
        onClick={() => onParse(doc.id)}
        disabled={parsing}
      >
        {parsing ? <RefreshCw className="w-3 h-3 animate-spin" /> : <Sparkles className="w-3 h-3" />}
        Parse Now
      </Button>
    </Card>
  );
}

const EVIDENCE_TYPES = [
  { id: 'all', label: 'All Types' },
  { id: 'document', label: 'Documents' },
  { id: 'screenshot', label: 'Screenshots' },
  { id: 'spreadsheet', label: 'Spreadsheets' },
  { id: 'report', label: 'Reports' },
  { id: 'data', label: 'Data Exports' },
] as const;

type EvidenceTypeId = typeof EVIDENCE_TYPES[number]['id'];

function getEvidenceIcon(metadata?: Record<string, any>) {
  const ext = (metadata?.filename || metadata?.type || '').toLowerCase();
  if (ext.includes('png') || ext.includes('jpg') || ext.includes('jpeg') || ext.includes('screenshot')) return Image;
  if (ext.includes('xls') || ext.includes('xlsx') || ext.includes('csv')) return FileSpreadsheet;
  if (ext.includes('sql') || ext.includes('json') || ext.includes('xml') || ext.includes('code')) return FileCode;
  if (ext.includes('table') || ext.includes('data')) return Table2;
  return FileText;
}

function EvidenceCard({ item, onOpenAderm }: { item: SearchResult; onOpenAderm: () => void }) {
  const Icon = getEvidenceIcon(item.metadata);
  const auditCode = item.metadata?.audit_code || item.metadata?.auditCode;
  const uploadedBy = item.metadata?.uploaded_by || item.metadata?.uploadedBy;
  const uploadedAt = item.metadata?.uploaded_at || item.metadata?.uploadedAt || item.metadata?.created_at;

  return (
    <Card className="p-4 hover:shadow-md transition-all border border-gray-200 flex flex-col gap-3">
      <div className="flex items-start gap-3">
        <div className="w-10 h-10 rounded-lg bg-[#003087]/10 flex items-center justify-center flex-shrink-0">
          <Icon className="w-5 h-5 text-[#003087]" />
        </div>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-semibold text-foreground line-clamp-2 leading-snug">{item.title}</p>
          <div className="flex flex-wrap gap-1.5 mt-1.5">
            {auditCode && (
              <Badge variant="outline" className="text-xs border-[#003087]/30 text-[#003087]">
                <Tag className="w-2.5 h-2.5 mr-1" />
                {auditCode}
              </Badge>
            )}
            {item.metadata?.type && (
              <Badge variant="outline" className="text-xs text-muted-foreground">
                {item.metadata.type}
              </Badge>
            )}
          </div>
        </div>
        {item.similarity != null && (
          <span className="text-xs text-muted-foreground flex-shrink-0">{Math.round(item.similarity * 100)}%</span>
        )}
      </div>

      {item.excerpt && (
        <p className="text-xs text-muted-foreground leading-relaxed line-clamp-2 pl-13">
          {item.excerpt}
        </p>
      )}

      <div className="flex items-center justify-between pt-1 border-t border-gray-100 text-xs text-muted-foreground">
        <span>{uploadedBy ? `By ${uploadedBy}` : ''}</span>
        {uploadedAt && <span>{new Date(uploadedAt).toLocaleDateString()}</span>}
      </div>

      <Button
        variant="outline"
        size="sm"
        className="text-xs h-7 gap-1 w-full"
        onClick={onOpenAderm}
        disabled={!ADERM_URL}
      >
        <ExternalLink className="w-3 h-3" />
        Open in ADERM
      </Button>
    </Card>
  );
}

export function EvidenceVault() {
  const [search, setSearch] = useState('');
  const [activeType, setActiveType] = useState<EvidenceTypeId>('all');
  const [auditFilter, setAuditFilter] = useState('all');
  const [results, setResults] = useState<SearchResult[]>([]);
  const [audits, setAudits] = useState<Audit[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [hasSearched, setHasSearched] = useState(false);

  // ADERM pending documents
  const [pendingDocs, setPendingDocs] = useState<AdemrPendingDoc[]>([]);
  const [parsingId, setParsingId] = useState<string | null>(null);
  // auto-parse toggle per audit: auditId -> boolean
  const [autoParseMap, setAutoParseMap] = useState<Record<string, boolean>>({});

  const openAderm = useCallback(() => {
    if (ADERM_URL) window.open(ADERM_URL, '_blank', 'noopener,noreferrer');
  }, []);

  // Load audits for filter dropdown and fetch pending ADERM docs for each
  useEffect(() => {
    auditService.getAudits({ limit: 50 }).then(async res => {
      if (!res.data?.audits) return;
      const loadedAudits: Audit[] = res.data.audits;
      setAudits(loadedAudits);

      // Seed autoParseMap from audit flags
      const apMap: Record<string, boolean> = {};
      loadedAudits.forEach((a: any) => {
        apMap[a.id] = !!a.autoParseDocuments;
      });
      setAutoParseMap(apMap);

      // Collect pending docs from all audits in parallel
      const docArrays = await Promise.all(
        loadedAudits.map(a =>
          api.get<{ documents: AdemrPendingDoc[] }>(`/audits/${a.id}/documents/pending-parse`)
            .then(r => r.data?.documents ?? [])
            .catch(() => [] as AdemrPendingDoc[])
        )
      );
      setPendingDocs(docArrays.flat());
    }).catch(() => {});
  }, []);

  const handleParse = useCallback(async (docId: string) => {
    setParsingId(docId);
    try {
      await api.post(`/audits/documents/${docId}/parse`);
      // Optimistically remove from pending list
      setPendingDocs(prev => prev.filter(d => d.id !== docId));
    } catch {
      // leave in list so user can retry
    } finally {
      setParsingId(null);
    }
  }, []);

  const handleToggleAutoParse = useCallback(async (auditId: string, enabled: boolean) => {
    setAutoParseMap(prev => ({ ...prev, [auditId]: enabled }));
    try {
      await api.patch(`/audits/${auditId}/auto-parse`, { enabled });
    } catch {
      // revert on failure
      setAutoParseMap(prev => ({ ...prev, [auditId]: !enabled }));
    }
  }, []);

  const doSearch = useCallback(async (query: string, type: EvidenceTypeId, audit: string) => {
    setLoading(true);
    setError(null);
    try {
      const term = query.trim() || 'evidence document proof control test';
      const res = await aiService.search(term, {
        n_results: 24,
        collections: ['evidence_library'],
      });

      let filtered = res.results.filter(r => r.type === 'document');

      if (audit !== 'all') {
        filtered = filtered.filter(r =>
          r.metadata?.audit_code === audit || r.metadata?.auditCode === audit
        );
      }

      if (type !== 'all') {
        filtered = filtered.filter(r => {
          const t = (r.metadata?.type || r.metadata?.filename || '').toLowerCase();
          if (type === 'screenshot') return t.includes('png') || t.includes('jpg') || t.includes('screenshot');
          if (type === 'spreadsheet') return t.includes('xls') || t.includes('csv');
          if (type === 'report') return t.includes('report') || t.includes('pdf');
          if (type === 'data') return t.includes('json') || t.includes('xml') || t.includes('sql') || t.includes('data');
          return true;
        });
      }

      setResults(filtered);
      setHasSearched(true);
    } catch (e: any) {
      setError(e.message || 'Failed to load evidence');
      setResults([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    doSearch('', 'all', 'all');
  }, [doSearch]);

  useEffect(() => {
    doSearch(search, activeType, auditFilter);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeType, auditFilter]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    doSearch(search, activeType, auditFilter);
  };

  return (
    <div className="space-y-6 pb-8">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#E31E24] flex items-center justify-center">
            <Lock className="w-5 h-5 text-white" />
          </div>
          <div>
            <h2 className="text-2xl font-bold text-[#003087]">Evidence Vault</h2>
            <p className="text-sm text-muted-foreground">Secure, indexed audit evidence linked to findings</p>
          </div>
        </div>
        <Button
          className="gap-2 bg-[#003087] hover:bg-[#003087]/90"
          onClick={openAderm}
          disabled={!ADERM_URL}
          title={!ADERM_URL ? 'ADERM URL not configured' : 'Manage evidence in ADERM'}
        >
          <FolderOpen className="w-4 h-4" />
          Manage in ADERM
          <ExternalLink className="w-3 h-3" />
        </Button>
      </div>

      {/* Security note */}
      <Card className="p-3 bg-[#E31E24]/5 border border-[#E31E24]/20 flex items-center gap-3">
        <Shield className="w-4 h-4 text-[#E31E24] flex-shrink-0" />
        <p className="text-xs text-[#E31E24]/80 leading-relaxed">
          <strong>Vault security:</strong> Evidence is stored with access controls in ADERM. Only authorised auditors can access evidence for audits they are assigned to. For uploads and access management, use ADERM directly.
        </p>
      </Card>

      {/* ADERM pending documents */}
      {pendingDocs.length > 0 && (
        <div className="space-y-2">
          <div className="flex items-center gap-2">
            <Clock className="w-4 h-4 text-amber-500" />
            <p className="text-sm font-semibold text-foreground">
              Approved by ADERM — Awaiting Parse
            </p>
            <Badge className="bg-amber-100 text-amber-700 border-0 text-xs">{pendingDocs.length}</Badge>
          </div>
          <p className="text-xs text-muted-foreground">
            These documents were approved in ADERM. Click <strong>Parse Now</strong> to extract and index them, or enable auto-parse per audit below.
          </p>
          <div className="space-y-2">
            {pendingDocs.map(doc => {
              const parentAudit = audits.find(a => a.id === doc.auditId);
              return (
                <div key={doc.id} className="space-y-1">
                  <PendingDocCard
                    doc={doc}
                    auditCode={parentAudit?.auditCode}
                    onParse={handleParse}
                    parsing={parsingId === doc.id}
                  />
                  {parentAudit && (
                    <div className="flex items-center gap-2 pl-2">
                      <button
                        className="flex items-center gap-1.5 text-xs text-muted-foreground hover:text-foreground transition-colors"
                        onClick={() => handleToggleAutoParse(parentAudit.id, !autoParseMap[parentAudit.id])}
                      >
                        {autoParseMap[parentAudit.id]
                          ? <ToggleRight className="w-4 h-4 text-[#00A651]" />
                          : <ToggleLeft className="w-4 h-4 text-gray-400" />
                        }
                        Auto-parse future documents for {parentAudit.auditCode}
                      </button>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Search + Filters */}
      <div className="flex flex-col gap-3">
        <form onSubmit={handleSearch} className="flex gap-2">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
            <Input
              placeholder="Search evidence by description, finding, or keyword…"
              value={search}
              onChange={e => setSearch(e.target.value)}
              className="pl-9"
            />
          </div>
          <Button type="submit" variant="outline" className="gap-1 px-4">
            <Search className="w-4 h-4" />
            Search
          </Button>
          <Button type="button" variant="ghost" size="icon" onClick={() => doSearch(search, activeType, auditFilter)}>
            <RefreshCw className={`w-4 h-4 text-muted-foreground ${loading ? 'animate-spin' : ''}`} />
          </Button>
        </form>

        <div className="flex items-center gap-3 flex-wrap">
          {/* Audit filter */}
          <div className="flex items-center gap-2">
            <Filter className="w-3.5 h-3.5 text-muted-foreground flex-shrink-0" />
            <select
              value={auditFilter}
              onChange={e => setAuditFilter(e.target.value)}
              className="text-xs border border-gray-200 rounded-lg px-2 py-1.5 bg-white text-foreground focus:outline-none focus:ring-1 focus:ring-[#003087]"
            >
              <option value="all">All Audits</option>
              {audits.map(a => (
                <option key={a.id} value={a.auditCode}>{a.auditCode} — {a.name}</option>
              ))}
            </select>
          </div>

          {/* Type filter pills */}
          <div className="flex items-center gap-1.5 flex-wrap">
            {EVIDENCE_TYPES.map(t => (
              <button
                key={t.id}
                onClick={() => setActiveType(t.id)}
                className={`px-2.5 py-1 rounded-full text-xs font-medium transition-all border ${
                  activeType === t.id
                    ? 'bg-[#003087] text-white border-[#003087]'
                    : 'bg-white text-muted-foreground border-gray-200 hover:border-gray-400'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Loading skeletons */}
      {loading && (
        <div className="grid grid-cols-2 gap-4">
          {[...Array(6)].map((_, i) => (
            <Card key={i} className="p-4 animate-pulse">
              <div className="flex gap-3">
                <div className="w-10 h-10 bg-gray-200 rounded-lg flex-shrink-0" />
                <div className="flex-1 space-y-2">
                  <div className="h-4 bg-gray-200 rounded w-4/5" />
                  <div className="h-3 bg-gray-100 rounded w-1/3" />
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}

      {/* Error state */}
      {!loading && error && (
        <Card className="p-6 border border-red-200 bg-red-50">
          <div className="flex items-start gap-3">
            <AlertCircle className="w-5 h-5 text-red-500 flex-shrink-0 mt-0.5" />
            <div>
              <p className="text-sm font-semibold text-red-700">Could not load evidence</p>
              <p className="text-xs text-red-600 mt-1">{error}</p>
              <p className="text-xs text-red-500 mt-2">
                The vector database may be offline. Evidence is stored in ADERM — access it directly.
              </p>
              <Button variant="outline" size="sm" className="mt-3 gap-1" onClick={openAderm} disabled={!ADERM_URL}>
                <ExternalLink className="w-3 h-3" />
                Open ADERM
              </Button>
            </div>
          </div>
        </Card>
      )}

      {/* Empty state */}
      {!loading && !error && hasSearched && results.length === 0 && (
        <Card className="p-8 text-center border border-dashed border-gray-300">
          <Lock className="w-10 h-10 text-muted-foreground mx-auto mb-3" />
          <p className="text-sm font-semibold text-foreground">No evidence found</p>
          <p className="text-xs text-muted-foreground mt-1 mb-4">
            {search ? `No results for "${search}"` : 'No evidence has been indexed yet'}
          </p>
          <p className="text-xs text-muted-foreground mb-4">
            Upload and tag evidence in ADERM, then it becomes searchable here.
          </p>
          {ADERM_URL && (
            <Button variant="outline" size="sm" className="gap-1" onClick={openAderm}>
              <ExternalLink className="w-3 h-3" />
              Upload in ADERM
            </Button>
          )}
        </Card>
      )}

      {/* Results */}
      {!loading && !error && results.length > 0 && (
        <>
          <div className="flex items-center justify-between">
            <p className="text-xs text-muted-foreground">
              {results.length} {results.length === 1 ? 'item' : 'items'}
              {auditFilter !== 'all' && ` for ${auditFilter}`}
            </p>
            {ADERM_URL && (
              <button
                onClick={openAderm}
                className="text-xs text-[#003087] hover:underline flex items-center gap-1"
              >
                Manage all in ADERM
                <ChevronRight className="w-3 h-3" />
              </button>
            )}
          </div>
          <div className="grid grid-cols-2 gap-4">
            {results.map(item => (
              <EvidenceCard key={item.id} item={item} onOpenAderm={openAderm} />
            ))}
          </div>
        </>
      )}

      {/* ADERM not configured */}
      {!ADERM_URL && (
        <Card className="p-3 bg-amber-50 border border-amber-200">
          <p className="text-xs text-amber-700">
            <strong>ADERM not configured.</strong> Set <code className="bg-amber-100 px-1 rounded">VITE_ADERM_URL</code> in your <code className="bg-amber-100 px-1 rounded">.env</code> to enable ADERM integration.
          </p>
        </Card>
      )}
    </div>
  );
}
