import { AlertTriangle, Brain, ClipboardList, FileText, HelpCircle, Loader2, Lock, LogOut, Moon, Search, Shield, Sparkles, Sun, User, X } from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../../../contexts/AuthContext';
import { useSocket } from '../../../contexts/SocketContext';
import { useTheme } from '../../../contexts/ThemeContext';
import type { QueryResponse, SearchResult } from '../../../services/ai.service';
import { aiService } from '../../../services/ai.service';
import type { User as AuthUser } from '../../../types/auth';
import { UserRole } from '../../../types/auth';
import { Avatar, AvatarFallback } from '../ui/avatar';
import { Badge } from '../ui/badge';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '../ui/dialog';
import {
    DropdownMenu,
    DropdownMenuContent,
    DropdownMenuItem,
    DropdownMenuLabel,
    DropdownMenuSeparator,
    DropdownMenuTrigger,
} from '../ui/dropdown-menu';
import { Input } from '../ui/input';

const SEVERITY_COLOR: Record<string, string> = {
  critical: 'text-red-600',
  high: 'text-amber-600',
  medium: 'text-blue-600',
  low: 'text-green-600',
};

const COLLECTION_LABEL: Record<string, string> = {
  audit_policies: 'Policy',
  audit_procedures: 'Procedure',
  past_audits: 'Past Audit',
  evidence_library: 'Evidence',
  control_frameworks: 'Control',
  regulations: 'Regulation',
};

interface TopNavigationProps {
  userData: any;
  user: AuthUser | null;
  activeNav: string;
  setActiveNav: (nav: string) => void;
}

export function TopNavigation({ userData, user, activeNav, setActiveNav }: TopNavigationProps) {
  const navigate = useNavigate();
  const { logout, hasRole } = useAuth();
  const { isDark, toggleTheme } = useTheme();
  const { connected } = useSocket();

  // --- Search state ---
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<SearchResult[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [askOpen, setAskOpen] = useState(false);
  const [askAnswer, setAskAnswer] = useState<QueryResponse | null>(null);
  const [askLoading, setAskLoading] = useState(false);
  const searchRef = useRef<HTMLDivElement>(null);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Debounced search
  useEffect(() => {
    if (debounceRef.current) clearTimeout(debounceRef.current);
    if (!searchQuery.trim() || searchQuery.length < 2) {
      setSearchResults([]);
      setSearchOpen(false);
      return;
    }
    debounceRef.current = setTimeout(async () => {
      setIsSearching(true);
      try {
        const res = await aiService.search(searchQuery, { n_results: 5 });
        setSearchResults(res.results);
        setSearchOpen(true);
      } catch {
        setSearchResults([]);
      } finally {
        setIsSearching(false);
      }
    }, 300);
    return () => { if (debounceRef.current) clearTimeout(debounceRef.current); };
  }, [searchQuery]);

  // Close dropdown on outside click
  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (searchRef.current && !searchRef.current.contains(e.target as Node)) {
        setSearchOpen(false);
      }
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  const handleAsk = useCallback(async () => {
    if (!searchQuery.trim()) return;
    setSearchOpen(false);
    setAskLoading(true);
    setAskAnswer(null);
    setAskOpen(true);
    try {
      const res = await aiService.query(searchQuery);
      setAskAnswer(res);
    } catch (e: any) {
      setAskAnswer({ answer: `Error: ${e.message}`, sources: [], context_used: [] });
    } finally {
      setAskLoading(false);
    }
  }, [searchQuery]);

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') handleAsk();
    if (e.key === 'Escape') { setSearchOpen(false); setSearchQuery(''); }
  };

  const grouped = {
    audit: searchResults.filter(r => r.type === 'audit'),
    finding: searchResults.filter(r => r.type === 'finding'),
    document: searchResults.filter(r => r.type === 'document'),
  };

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  // Role-based navigation items
  const getNavItems = () => {
    const baseItems = [
      { id: 'dashboard', label: 'Dashboard', roles: [UserRole.AUDITOR, UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN] },
      { id: 'workflows', label: 'Workflows', roles: [UserRole.AUDITOR, UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN] },
      { id: 'agents', label: 'Agents', roles: [UserRole.AUDITOR, UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN] },
      { id: 'documents', label: 'Documents', roles: [UserRole.AUDITOR, UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN] },
      { id: 'document-review', label: 'Doc Review', roles: [UserRole.AUDITOR, UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN] },
      { id: 'reports', label: 'Reports', roles: [UserRole.AUDITOR, UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN] },
      { id: 'findings', label: 'Findings', roles: [UserRole.AUDITOR, UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN] },
      { id: 'compliance', label: 'Compliance', roles: [UserRole.AUDITOR, UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN] },
      { id: 'timeline', label: 'Timeline', roles: [UserRole.AUDITOR, UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN] },
      { id: 'heatmap', label: 'Heatmap', roles: [UserRole.AUDITOR, UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN] },
      { id: 'search', label: 'Search', roles: [UserRole.AUDITOR, UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN] },
      { id: 'comparison', label: 'Compare', roles: [UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN] },
      { id: 'docs-faq', label: 'Docs', roles: [UserRole.AUDITOR, UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN] },
      { id: 'system', label: 'System', roles: [UserRole.SUPER_ADMIN] },
      { id: 'ai-training', label: 'AI Training', roles: [UserRole.SUPER_ADMIN] },
    ];

    // Filter nav items based on user role
    return baseItems.filter(item => user && hasRole(item.roles));
  };

  const navItems = getNavItems();

  return (
    <nav className="fixed top-0 left-0 right-0 z-50 bg-white/70 backdrop-blur-xl border-b border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
      <div className="max-w-[1920px] mx-auto px-6 py-3">
        <div className="flex items-center justify-between">
          {/* Left Section */}
          <div className="flex items-center gap-6">
            {/* Logo */}
            <div className="flex items-center gap-2">
              <div className="w-10 h-10 rounded-lg bg-[#003087] flex items-center justify-center">
                <Sparkles className="w-5 h-5 text-white" />
              </div>
              <div>
                <h1 className="text-lg font-bold text-[#003087]">AURA</h1>
                <p className="text-xs text-muted-foreground leading-none">Audit Intelligence</p>
              </div>
            </div>

            {/* Global Search */}
            <div className="relative w-56" ref={searchRef}>
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground pointer-events-none" />
              {isSearching
                ? <Loader2 className="absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-[#D4AF37] animate-spin" />
                : searchQuery
                  ? <button onClick={() => { setSearchQuery(''); setSearchOpen(false); }} className="absolute right-3 top-1/2 -translate-y-1/2">
                      <X className="w-4 h-4 text-muted-foreground hover:text-gray-700" />
                    </button>
                  : <Sparkles className="absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-[#D4AF37] pointer-events-none" />
              }
              <Input
                placeholder="Ask AURA anything…"
                value={searchQuery}
                onChange={e => setSearchQuery(e.target.value)}
                onKeyDown={handleKeyDown}
                onFocus={() => searchResults.length > 0 && setSearchOpen(true)}
                className="pl-10 pr-10 bg-white/50 border-gray-200 focus:border-[#003087]"
              />

              {/* Results dropdown */}
              {searchOpen && (
                <div className="absolute top-full mt-1 left-0 w-full bg-white border border-gray-200 rounded-xl shadow-xl z-50 overflow-hidden max-h-[480px] overflow-y-auto">
                  {searchResults.length === 0 ? (
                    <p className="text-sm text-muted-foreground px-4 py-3">No results found</p>
                  ) : (
                    <div className="py-1">
                      {/* Audits */}
                      {grouped.audit.length > 0 && (
                        <div>
                          <p className="text-[10px] font-semibold text-muted-foreground uppercase tracking-wider px-4 pt-2 pb-1">Audits</p>
                          {grouped.audit.map(r => (
                            <button key={r.id} onClick={() => { setActiveNav('audits'); setSearchOpen(false); setSearchQuery(''); }}
                              className="w-full flex items-center gap-3 px-4 py-2 hover:bg-gray-50 text-left">
                              <ClipboardList className="w-4 h-4 text-[#003087] flex-shrink-0" />
                              <div className="flex-1 min-w-0">
                                <p className="text-sm font-medium truncate">{r.title}</p>
                                <p className="text-xs text-muted-foreground">{r.code} · {r.status}</p>
                              </div>
                              {r.riskLevel && <span className={`text-xs font-medium ${SEVERITY_COLOR[r.riskLevel] || ''}`}>{r.riskLevel}</span>}
                            </button>
                          ))}
                        </div>
                      )}

                      {/* Findings */}
                      {grouped.finding.length > 0 && (
                        <div>
                          <p className="text-[10px] font-semibold text-muted-foreground uppercase tracking-wider px-4 pt-2 pb-1">Findings</p>
                          {grouped.finding.map(r => (
                            <button key={r.id} onClick={() => { setActiveNav('findings'); setSearchOpen(false); setSearchQuery(''); }}
                              className="w-full flex items-center gap-3 px-4 py-2 hover:bg-gray-50 text-left">
                              <AlertTriangle className={`w-4 h-4 flex-shrink-0 ${SEVERITY_COLOR[r.severity || ''] || 'text-gray-400'}`} />
                              <div className="flex-1 min-w-0">
                                <p className="text-sm font-medium truncate">{r.title}</p>
                                <p className="text-xs text-muted-foreground capitalize">{r.severity} · {r.status?.replace('_', ' ')}</p>
                              </div>
                            </button>
                          ))}
                        </div>
                      )}

                      {/* Documents */}
                      {grouped.document.length > 0 && (
                        <div>
                          <p className="text-[10px] font-semibold text-muted-foreground uppercase tracking-wider px-4 pt-2 pb-1">Documents</p>
                          {grouped.document.map((r, i) => (
                            <button key={r.id || i} onClick={() => { setActiveNav('documents'); setSearchOpen(false); setSearchQuery(''); }}
                              className="w-full flex items-center gap-3 px-4 py-2 hover:bg-gray-50 text-left">
                              <FileText className="w-4 h-4 text-gray-400 flex-shrink-0" />
                              <div className="flex-1 min-w-0">
                                <p className="text-sm font-medium truncate">{r.title}</p>
                                <p className="text-xs text-muted-foreground">{COLLECTION_LABEL[r.collection || ''] || r.collection} · {Math.round((r.similarity || 0) * 100)}% match</p>
                              </div>
                            </button>
                          ))}
                        </div>
                      )}

                      {/* Footer: Ask AURA + See full results */}
                      <div className="border-t border-gray-100 mt-1">
                        <button onClick={handleAsk}
                          className="w-full flex items-center gap-2 px-4 py-2.5 hover:bg-[#003087]/5 text-left">
                          <Sparkles className="w-4 h-4 text-[#D4AF37]" />
                          <span className="text-sm text-[#003087] font-medium">Ask AURA: "{searchQuery}"</span>
                        </button>
                        <button
                          onClick={() => {
                            sessionStorage.setItem('aura_search_init', searchQuery);
                            setActiveNav('search');
                            setSearchOpen(false);
                            setSearchQuery('');
                          }}
                          className="w-full flex items-center gap-2 px-4 py-2 hover:bg-gray-50 text-left border-t border-gray-50"
                        >
                          <Search className="w-3.5 h-3.5 text-muted-foreground" />
                          <span className="text-xs text-muted-foreground">See full results for "{searchQuery}"</span>
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* RAG Answer Dialog */}
            <Dialog open={askOpen} onOpenChange={setAskOpen}>
              <DialogContent className="max-w-2xl max-h-[80vh] overflow-y-auto">
                <DialogHeader>
                  <DialogTitle className="flex items-center gap-2 text-[#003087]">
                    <Sparkles className="w-4 h-4 text-[#D4AF37]" />
                    {searchQuery}
                  </DialogTitle>
                </DialogHeader>
                {askLoading ? (
                  <div className="flex items-center justify-center py-12 gap-3">
                    <Loader2 className="w-5 h-5 animate-spin text-[#003087]" />
                    <span className="text-sm text-muted-foreground">AURA is thinking…</span>
                  </div>
                ) : askAnswer ? (
                  <div className="space-y-4 mt-2">
                    <p className="text-sm text-gray-700 leading-relaxed whitespace-pre-wrap">{askAnswer.answer}</p>
                    {askAnswer.sources?.length > 0 && (
                      <div className="border-t pt-3">
                        <p className="text-xs font-semibold text-muted-foreground mb-2">Sources</p>
                        <div className="space-y-1">
                          {askAnswer.sources.slice(0, 4).map((s, i) => (
                            <div key={i} className="flex items-center gap-2 text-xs text-muted-foreground">
                              <FileText className="w-3 h-3" />
                              <span>{s.metadata?.title || s.metadata?.collection || s.id}</span>
                              {s.similarity && <span className="ml-auto">{Math.round(s.similarity * 100)}%</span>}
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                ) : null}
              </DialogContent>
            </Dialog>
          </div>

          {/* Center Section - Nav Pills */}
          <div className="flex-1 min-w-0 flex items-center justify-center gap-1 overflow-x-auto px-2 [&::-webkit-scrollbar]:hidden [-ms-overflow-style:none] [scrollbar-width:none]">
            {navItems.map((item) => {
              const isRoute = item.id === 'ai-training';
              return (
                <button
                  key={item.id}
                  onClick={() => isRoute ? navigate('/ai-training') : setActiveNav(item.id)}
                  className={`flex-shrink-0 px-3 py-1.5 rounded-lg text-xs font-medium transition-all flex items-center gap-1.5 ${
                    activeNav === item.id
                      ? 'bg-[#003087] text-white shadow-md'
                      : 'text-gray-600 hover:bg-gray-100'
                  }`}
                >
                  {item.id === 'ai-training' && <Brain className="w-3.5 h-3.5" />}
                  {item.label}
                </button>
              );
            })}
          </div>

          {/* Right Section */}
          <div className="flex items-center gap-4">
            {/* Dark mode toggle */}
            <button
              onClick={toggleTheme}
              className="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-white/10 transition-colors"
              title={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
            >
              {isDark
                ? <Sun className="w-5 h-5 text-[#D4AF37]" />
                : <Moon className="w-5 h-5 text-gray-600" />
              }
            </button>
            {/* Profile Dropdown */}
            <DropdownMenu>
              <DropdownMenuTrigger className="outline-none">
                <div className="flex items-center gap-3 p-1.5 pr-3 rounded-lg hover:bg-gray-100 transition-colors">
                  <Avatar className="w-8 h-8 border-2 border-[#003087]">
                    <AvatarFallback className="bg-[#003087]/10 text-[#003087]">
                      {userData.name.split(' ').map((n: string) => n[0]).join('')}
                    </AvatarFallback>
                  </Avatar>
                  <div className="text-left">
                    <p className="text-sm font-medium text-foreground leading-none">{userData.name}</p>
                    <p className="text-xs text-muted-foreground leading-none mt-0.5">{userData.role}</p>
                  </div>
                </div>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-56">
                <DropdownMenuLabel>My Account</DropdownMenuLabel>
                <DropdownMenuSeparator />
                <DropdownMenuItem>
                  <User className="w-4 h-4 mr-2" />
                  My Profile
                </DropdownMenuItem>
                <DropdownMenuItem onClick={() => setActiveNav('security')}>
                  <Lock className="w-4 h-4 mr-2" />
                  Security &amp; 2FA
                </DropdownMenuItem>
                {user && (
                  <DropdownMenuItem>
                    <Shield className="w-4 h-4 mr-2" />
                    Role: {user.role.replace('_', ' ').toUpperCase()}
                  </DropdownMenuItem>
                )}
                <DropdownMenuItem>
                  <HelpCircle className="w-4 h-4 mr-2" />
                  Help & Support
                </DropdownMenuItem>
                <DropdownMenuSeparator />
                <DropdownMenuItem onClick={handleLogout} className="text-[#E31E24]">
                  <LogOut className="w-4 h-4 mr-2" />
                  Logout
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>

            {/* Security Badge */}
            <Badge variant="outline" className="gap-1 border-[#00A651] text-[#00A651]">
              <div className="w-2 h-2 rounded-full bg-[#00A651] animate-pulse" />
              Secure
            </Badge>
            <div
              className="w-2 h-2 rounded-full"
              style={{ backgroundColor: connected ? '#00A651' : '#6C757D' }}
              title={connected ? 'Real-time connected' : 'Real-time disconnected'}
            />
          </div>
        </div>
      </div>
    </nav>
  );
}
