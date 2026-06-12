import {
  AlertCircle, BookOpen, ChevronDown, ChevronRight, Edit2, ExternalLink,
  FileText, GraduationCap, HelpCircle, Keyboard, Loader2, Plus, Rocket,
  Search, Shield, Trash2, Users, X, Zap,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useAuth } from '../../../contexts/AuthContext';
import { documentationService } from '../../../services/documentation.service';
import type { DocPage, CreateDocPageRequest } from '../../../services/documentation.service';
import { UserRole } from '../../../types/auth';
import { Badge } from '../ui/badge';
import { Button } from '../ui/button';
import { Card } from '../ui/card';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '../ui/dialog';
import { Input } from '../ui/input';

// ── Category → visual config ────────────────────────────────────────────────

interface CategoryStyle { color: string; icon: React.ElementType }

const CATEGORY_STYLES: Record<string, CategoryStyle> = {
  'Getting Started':       { color: '#003087', icon: Rocket },
  'Audits & Findings':     { color: '#00A651', icon: FileText },
  'Documents & Reports':   { color: '#D4AF37', icon: BookOpen },
  'AI & Agents':           { color: '#6C757D', icon: Zap },
  'External Applications': { color: '#E31E24', icon: ExternalLink },
  'Administration':        { color: '#495057', icon: Users },
};

const DEFAULT_STYLE: CategoryStyle = { color: '#003087', icon: HelpCircle };

function styleFor(category: string): CategoryStyle {
  return CATEGORY_STYLES[category] ?? DEFAULT_STYLE;
}

const SHORTCUTS = [
  { keys: ['Ctrl', 'K'], desc: 'Focus "Ask AURA" global search bar' },
  { keys: ['Enter'],     desc: 'Submit AI query from search bar' },
  { keys: ['Esc'],       desc: 'Close dialogs, dropdowns, and search results' },
  { keys: ['Ctrl', 'N'], desc: 'New Audit (when on Dashboard)' },
];

// ── Helpers ─────────────────────────────────────────────────────────────────

function highlight(text: string, query: string) {
  if (!query.trim()) return <>{text}</>;
  const re = new RegExp(`(${query.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'gi');
  return (
    <>
      {text.split(re).map((part, i) =>
        re.test(part)
          ? <mark key={i} className="bg-yellow-200 text-yellow-900 rounded px-0.5">{part}</mark>
          : <span key={i}>{part}</span>
      )}
    </>
  );
}

// ── Article item (read view) ─────────────────────────────────────────────────

function ArticleItem({
  page, query, color, isAdmin, onEdit, onDelete,
}: {
  page: DocPage;
  query: string;
  color: string;
  isAdmin: boolean;
  onEdit: (p: DocPage) => void;
  onDelete: (p: DocPage) => void;
}) {
  const [open, setOpen] = useState(false);
  const autoOpen = !!query && (
    page.title.toLowerCase().includes(query.toLowerCase()) ||
    page.content.toLowerCase().includes(query.toLowerCase())
  );
  const isOpen = open || autoOpen;

  return (
    <Card className="overflow-hidden border border-gray-200">
      <div className="flex items-start gap-1">
        <button
          className="flex-1 flex items-start justify-between gap-3 p-3.5 text-left hover:bg-gray-50 transition-colors"
          onClick={() => setOpen(v => !v)}
        >
          <div className="flex items-start gap-2.5 flex-1 min-w-0">
            <HelpCircle className="w-4 h-4 mt-0.5 flex-shrink-0" style={{ color }} />
            <span className="text-sm font-medium text-foreground leading-snug">
              {highlight(page.title, query)}
              {!page.isPublished && (
                <Badge variant="outline" className="ml-2 text-[10px] text-amber-600 border-amber-400">Draft</Badge>
              )}
            </span>
          </div>
          {isOpen
            ? <ChevronDown className="w-4 h-4 text-muted-foreground flex-shrink-0 mt-0.5" />
            : <ChevronRight className="w-4 h-4 text-muted-foreground flex-shrink-0 mt-0.5" />
          }
        </button>

        {isAdmin && (
          <div className="flex items-center gap-0.5 pt-3 pr-2">
            <button
              onClick={(e) => { e.stopPropagation(); onEdit(page); }}
              className="p-1.5 rounded hover:bg-blue-50 transition-colors"
              title="Edit article"
            >
              <Edit2 className="w-3.5 h-3.5 text-muted-foreground hover:text-blue-600" />
            </button>
            <button
              onClick={(e) => { e.stopPropagation(); onDelete(page); }}
              className="p-1.5 rounded hover:bg-red-50 transition-colors"
              title="Delete article"
            >
              <Trash2 className="w-3.5 h-3.5 text-muted-foreground hover:text-red-500" />
            </button>
          </div>
        )}
      </div>

      {isOpen && (
        <div className="px-4 pb-3 pt-0 pl-10">
          <p className="text-sm text-muted-foreground leading-relaxed whitespace-pre-line">
            {highlight(page.content, query)}
          </p>
          {page.updatedByName && (
            <p className="text-xs text-muted-foreground mt-2 opacity-60">
              Last edited by {page.updatedByName}
              {page.updatedAt ? ` · ${new Date(page.updatedAt).toLocaleDateString()}` : ''}
            </p>
          )}
        </div>
      )}
    </Card>
  );
}

// ── Category section ─────────────────────────────────────────────────────────

function CategorySection({
  category, pages, query, isAdmin, onEdit, onDelete,
}: {
  category: string;
  pages: DocPage[];
  query: string;
  isAdmin: boolean;
  onEdit: (p: DocPage) => void;
  onDelete: (p: DocPage) => void;
}) {
  const { color, icon: Icon } = styleFor(category);

  const visible = useMemo(() => {
    if (!query.trim()) return pages;
    const q = query.toLowerCase();
    return pages.filter(p =>
      p.title.toLowerCase().includes(q) ||
      p.content.toLowerCase().includes(q) ||
      p.summary?.toLowerCase().includes(q)
    );
  }, [pages, query]);

  if (visible.length === 0) return null;

  return (
    <div id={`doc-section-${category.replace(/\s+/g, '-').toLowerCase()}`}>
      <div className="flex items-center gap-2 mb-3">
        <div className="w-7 h-7 rounded-lg flex items-center justify-center" style={{ backgroundColor: `${color}15` }}>
          <Icon className="w-3.5 h-3.5" style={{ color }} />
        </div>
        <Badge variant="outline" style={{ borderColor: color, color, backgroundColor: `${color}10` }}>
          {category}
        </Badge>
        <span className="text-xs text-muted-foreground">{visible.length} article{visible.length !== 1 ? 's' : ''}</span>
      </div>
      <div className="space-y-2">
        {visible.map(p => (
          <ArticleItem
            key={p.id}
            page={p}
            query={query}
            color={color}
            isAdmin={isAdmin}
            onEdit={onEdit}
            onDelete={onDelete}
          />
        ))}
      </div>
    </div>
  );
}

// ── Edit / Create modal ──────────────────────────────────────────────────────

const KNOWN_CATEGORIES = Object.keys(CATEGORY_STYLES);

interface ArticleFormProps {
  initial?: DocPage | null;
  saving: boolean;
  onSave: (data: CreateDocPageRequest) => void;
  onClose: () => void;
}

function ArticleForm({ initial, saving, onSave, onClose }: ArticleFormProps) {
  const [title, setTitle]       = useState(initial?.title ?? '');
  const [category, setCategory] = useState(initial?.category ?? 'Getting Started');
  const [summary, setSummary]   = useState(initial?.summary ?? '');
  const [content, setContent]   = useState(initial?.content ?? '');
  const [published, setPublished] = useState(initial?.isPublished ?? true);
  const [order, setOrder]       = useState(String(initial?.displayOrder ?? 100));
  const [errors, setErrors]     = useState<Record<string, string>>({});

  const validate = () => {
    const e: Record<string, string> = {};
    if (!title.trim()) e.title = 'Title is required';
    if (!content.trim()) e.content = 'Content is required';
    if (!category.trim()) e.category = 'Category is required';
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  const handleSave = () => {
    if (!validate()) return;
    onSave({
      title: title.trim(),
      category: category.trim(),
      summary: summary.trim() || undefined,
      content: content.trim(),
      isPublished: published,
      displayOrder: parseInt(order, 10) || 100,
    });
  };

  return (
    <div className="space-y-4 mt-2">
      {/* Title */}
      <div>
        <label className="text-xs font-medium text-muted-foreground mb-1 block">Title *</label>
        <Input
          value={title}
          onChange={e => setTitle(e.target.value)}
          placeholder="e.g. How do I log a finding?"
          className={errors.title ? 'border-red-400' : ''}
        />
        {errors.title && <p className="text-xs text-red-500 mt-1">{errors.title}</p>}
      </div>

      {/* Category */}
      <div>
        <label className="text-xs font-medium text-muted-foreground mb-1 block">Category *</label>
        <Input
          list="doc-categories"
          value={category}
          onChange={e => setCategory(e.target.value)}
          placeholder="Select or type a category"
          className={errors.category ? 'border-red-400' : ''}
        />
        <datalist id="doc-categories">
          {KNOWN_CATEGORIES.map(c => <option key={c} value={c} />)}
        </datalist>
        {errors.category && <p className="text-xs text-red-500 mt-1">{errors.category}</p>}
      </div>

      {/* Summary */}
      <div>
        <label className="text-xs font-medium text-muted-foreground mb-1 block">
          Short summary <span className="text-muted-foreground/60">(optional — shown in search results)</span>
        </label>
        <Input
          value={summary}
          onChange={e => setSummary(e.target.value)}
          placeholder="One-sentence description"
          maxLength={500}
        />
      </div>

      {/* Content */}
      <div>
        <label className="text-xs font-medium text-muted-foreground mb-1 block">Content *</label>
        <textarea
          value={content}
          onChange={e => setContent(e.target.value)}
          placeholder="Write the full answer or documentation text here. Use plain text with line breaks for formatting."
          rows={10}
          className={`w-full rounded-md border bg-background px-3 py-2 text-sm placeholder:text-muted-foreground resize-y focus:outline-none focus:ring-2 focus:ring-[#003087] ${
            errors.content ? 'border-red-400' : 'border-input'
          }`}
        />
        {errors.content && <p className="text-xs text-red-500 mt-1">{errors.content}</p>}
      </div>

      {/* Display order + Published */}
      <div className="flex items-center gap-4">
        <div className="flex-1">
          <label className="text-xs font-medium text-muted-foreground mb-1 block">Display order</label>
          <Input
            type="number"
            min={0}
            max={10000}
            value={order}
            onChange={e => setOrder(e.target.value)}
            className="w-28"
          />
        </div>
        <div className="flex items-center gap-2 pt-4">
          <button
            type="button"
            onClick={() => setPublished(v => !v)}
            className={`relative inline-flex h-5 w-9 rounded-full transition-colors ${
              published ? 'bg-[#003087]' : 'bg-gray-300'
            }`}
          >
            <span className={`inline-block h-4 w-4 rounded-full bg-white shadow transform transition-transform mt-0.5 ${
              published ? 'translate-x-4' : 'translate-x-0.5'
            }`} />
          </button>
          <span className="text-sm text-muted-foreground">{published ? 'Published' : 'Draft'}</span>
        </div>
      </div>

      <DialogFooter>
        <Button variant="outline" onClick={onClose} disabled={saving}>Cancel</Button>
        <Button
          onClick={handleSave}
          disabled={saving}
          className="bg-[#003087] hover:bg-[#003087]/90 text-white"
        >
          {saving ? <Loader2 className="w-4 h-4 animate-spin mr-2" /> : null}
          {initial ? 'Save changes' : 'Create article'}
        </Button>
      </DialogFooter>
    </div>
  );
}

// ── Main component ────────────────────────────────────────────────────────────

export function DocsAndFaq() {
  const { user } = useAuth();
  const isAdmin = user?.role === UserRole.SUPER_ADMIN;

  const [pages, setPages]               = useState<DocPage[]>([]);
  const [loading, setLoading]           = useState(true);
  const [loadError, setLoadError]       = useState<string | null>(null);
  const [search, setSearch]             = useState('');
  const [activeSection, setActiveSection] = useState<string | null>(null);

  // Edit / create dialog
  const [editTarget, setEditTarget]     = useState<DocPage | null>(null);
  const [isCreating, setIsCreating]     = useState(false);
  const [saving, setSaving]             = useState(false);
  const [saveError, setSaveError]       = useState<string | null>(null);

  // Delete confirm dialog
  const [deleteTarget, setDeleteTarget] = useState<DocPage | null>(null);
  const [deleting, setDeleting]         = useState(false);

  const searchRef = useRef<HTMLInputElement>(null);

  // ── Load ──────────────────────────────────────────────────────────────────

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    const res = await documentationService.list({ include_content: true, limit: 200 });
    if (res.error || !res.data) {
      setLoadError(res.error ?? 'Failed to load documentation');
    } else {
      setPages(res.data.pages);
    }
    setLoading(false);
  }, []);

  useEffect(() => { load(); }, [load]);

  // ── Derived ───────────────────────────────────────────────────────────────

  const grouped = useMemo(() => {
    const map = new Map<string, DocPage[]>();
    const visible = isAdmin ? pages : pages.filter(p => p.isPublished);
    for (const p of visible) {
      const arr = map.get(p.category) ?? [];
      arr.push(p);
      map.set(p.category, arr);
    }
    return map;
  }, [pages, isAdmin]);

  const categories = useMemo(
    () => Array.from(grouped.keys()).sort((a, b) => {
      const ai = KNOWN_CATEGORIES.indexOf(a);
      const bi = KNOWN_CATEGORIES.indexOf(b);
      if (ai === -1 && bi === -1) return a.localeCompare(b);
      if (ai === -1) return 1;
      if (bi === -1) return -1;
      return ai - bi;
    }),
    [grouped],
  );

  const totalMatches = useMemo(() => {
    if (!search.trim()) return null;
    const q = search.toLowerCase();
    let n = 0;
    for (const arr of grouped.values()) {
      n += arr.filter(p =>
        p.title.toLowerCase().includes(q) ||
        p.content.toLowerCase().includes(q) ||
        p.summary?.toLowerCase().includes(q)
      ).length;
    }
    return n;
  }, [grouped, search]);

  const visibleCategories = useMemo(() => {
    if (!activeSection && !search) return categories;
    if (activeSection && !search) return categories.filter(c => c === activeSection);
    return categories;
  }, [categories, activeSection, search]);

  // ── Actions ───────────────────────────────────────────────────────────────

  const scrollTo = (cat: string) => {
    setActiveSection(cat);
    const id = `doc-section-${cat.replace(/\s+/g, '-').toLowerCase()}`;
    setTimeout(() => document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 50);
  };

  const handleCreate = async (data: CreateDocPageRequest) => {
    setSaving(true);
    setSaveError(null);
    const res = await documentationService.create(data);
    if (res.error || !res.data) {
      setSaveError(res.error ?? 'Failed to create article');
    } else {
      setPages(prev => [...prev, res.data!.page]);
      setIsCreating(false);
    }
    setSaving(false);
  };

  const handleUpdate = async (data: CreateDocPageRequest) => {
    if (!editTarget) return;
    setSaving(true);
    setSaveError(null);
    const res = await documentationService.update(editTarget.slug, data);
    if (res.error || !res.data) {
      setSaveError(res.error ?? 'Failed to save article');
    } else {
      setPages(prev => prev.map(p => p.id === editTarget.id ? res.data!.page : p));
      setEditTarget(null);
    }
    setSaving(false);
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    const res = await documentationService.remove(deleteTarget.slug);
    if (!res.error) {
      setPages(prev => prev.filter(p => p.id !== deleteTarget.id));
      setDeleteTarget(null);
    }
    setDeleting(false);
  };

  // ── Render ────────────────────────────────────────────────────────────────

  return (
    <div className="space-y-6 pb-8">
      {/* Header */}
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-xl bg-[#003087] flex items-center justify-center flex-shrink-0">
          <GraduationCap className="w-5 h-5 text-white" />
        </div>
        <div>
          <h2 className="text-2xl font-bold text-[#003087]">Documentation & Help</h2>
          <p className="text-sm text-muted-foreground">User guide and reference for AURA</p>
        </div>
        {isAdmin && (
          <Button
            size="sm"
            onClick={() => setIsCreating(true)}
            className="ml-auto bg-[#003087] hover:bg-[#003087]/90 text-white gap-1.5"
          >
            <Plus className="w-3.5 h-3.5" />
            New Article
          </Button>
        )}
      </div>

      {/* Loading / error */}
      {loading && (
        <div className="flex items-center justify-center py-16 gap-3">
          <Loader2 className="w-5 h-5 animate-spin text-[#003087]" />
          <span className="text-sm text-muted-foreground">Loading documentation…</span>
        </div>
      )}

      {!loading && loadError && (
        <Card className="p-6 text-center border-dashed border-red-200 bg-red-50">
          <AlertCircle className="w-8 h-8 text-red-400 mx-auto mb-2" />
          <p className="text-sm text-red-700">{loadError}</p>
          <Button variant="outline" size="sm" className="mt-3" onClick={load}>Retry</Button>
        </Card>
      )}

      {!loading && !loadError && (
        <>
          {/* Quick-nav cards */}
          {categories.length > 0 && (
            <div className="grid grid-cols-3 gap-3">
              {categories.slice(0, 6).map((cat) => {
                const { color, icon: Icon } = styleFor(cat);
                return (
                  <Card
                    key={cat}
                    className="p-3 flex flex-col items-center gap-1.5 cursor-pointer hover:shadow-md transition-all border border-gray-200 text-center"
                    onClick={() => { setSearch(''); scrollTo(cat); }}
                  >
                    <div className="w-7 h-7 rounded-lg flex items-center justify-center" style={{ backgroundColor: `${color}15` }}>
                      <Icon className="w-3.5 h-3.5" style={{ color }} />
                    </div>
                    <span className="text-xs font-medium text-foreground leading-tight">{cat}</span>
                  </Card>
                );
              })}
            </div>
          )}

          {/* Search */}
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
            <Input
              ref={searchRef}
              placeholder="Search documentation…"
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

          {search && (
            <p className="text-xs text-muted-foreground -mt-2">
              {totalMatches === 0
                ? `No results for "${search}"`
                : `${totalMatches} result${totalMatches !== 1 ? 's' : ''} for "${search}"`
              }
            </p>
          )}

          {/* Section filter pills */}
          {!search && categories.length > 1 && (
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
              {categories.map(cat => {
                const { color } = styleFor(cat);
                return (
                  <button
                    key={cat}
                    onClick={() => scrollTo(cat)}
                    className={`px-3 py-1 rounded-full text-xs font-medium border transition-all ${
                      activeSection === cat
                        ? 'text-white border-transparent'
                        : 'bg-white text-muted-foreground border-gray-200 hover:border-gray-400'
                    }`}
                    style={activeSection === cat ? { backgroundColor: color, borderColor: color } : {}}
                  >
                    {cat}
                  </button>
                );
              })}
            </div>
          )}

          {/* Articles */}
          {totalMatches === 0 && search ? (
            <Card className="p-8 text-center border-dashed border-gray-300">
              <AlertCircle className="w-8 h-8 text-muted-foreground mx-auto mb-2" />
              <p className="text-sm text-muted-foreground">No results for "{search}"</p>
              <p className="text-xs text-muted-foreground mt-1 mb-3">Try different keywords or browse sections below.</p>
              <Button variant="outline" size="sm" onClick={() => setSearch('')}>Clear search</Button>
            </Card>
          ) : (
            <div className="space-y-8">
              {visibleCategories.map(cat => (
                <CategorySection
                  key={cat}
                  category={cat}
                  pages={(grouped.get(cat) ?? []).sort((a, b) => a.displayOrder - b.displayOrder || a.title.localeCompare(b.title))}
                  query={search}
                  isAdmin={isAdmin}
                  onEdit={setEditTarget}
                  onDelete={setDeleteTarget}
                />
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
                  Contact the AURA support team at <strong>support@ecobank.com</strong> or use the
                  <strong> Contact Support</strong> button in the Learning & Support panel on the left sidebar.
                </p>
              </div>
            </div>
          </Card>
        </>
      )}

      {/* ── Create dialog ─────────────────────────────────────────────── */}
      <Dialog open={isCreating} onOpenChange={open => { if (!open) { setIsCreating(false); setSaveError(null); } }}>
        <DialogContent className="max-w-2xl max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle className="text-[#003087]">New article</DialogTitle>
          </DialogHeader>
          {saveError && (
            <p className="text-sm text-red-600 bg-red-50 border border-red-200 rounded px-3 py-2">{saveError}</p>
          )}
          <ArticleForm saving={saving} onSave={handleCreate} onClose={() => { setIsCreating(false); setSaveError(null); }} />
        </DialogContent>
      </Dialog>

      {/* ── Edit dialog ───────────────────────────────────────────────── */}
      <Dialog open={!!editTarget} onOpenChange={open => { if (!open) { setEditTarget(null); setSaveError(null); } }}>
        <DialogContent className="max-w-2xl max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle className="text-[#003087]">Edit article</DialogTitle>
          </DialogHeader>
          {saveError && (
            <p className="text-sm text-red-600 bg-red-50 border border-red-200 rounded px-3 py-2">{saveError}</p>
          )}
          <ArticleForm
            initial={editTarget}
            saving={saving}
            onSave={handleUpdate}
            onClose={() => { setEditTarget(null); setSaveError(null); }}
          />
        </DialogContent>
      </Dialog>

      {/* ── Delete confirm dialog ─────────────────────────────────────── */}
      <Dialog open={!!deleteTarget} onOpenChange={open => { if (!open) setDeleteTarget(null); }}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle className="text-[#E31E24]">Delete article</DialogTitle>
          </DialogHeader>
          <p className="text-sm text-muted-foreground">
            Are you sure you want to delete <strong>"{deleteTarget?.title}"</strong>? This cannot be undone.
          </p>
          <DialogFooter className="mt-4">
            <Button variant="outline" onClick={() => setDeleteTarget(null)} disabled={deleting}>Cancel</Button>
            <Button
              variant="destructive"
              onClick={handleDelete}
              disabled={deleting}
            >
              {deleting ? <Loader2 className="w-4 h-4 animate-spin mr-2" /> : null}
              Delete
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
