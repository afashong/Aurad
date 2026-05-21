import { useState, useEffect, useCallback } from 'react';
import {
  ClipboardList, FileText, AlertTriangle, MessageSquare,
  LogIn, LogOut, User, CheckCircle2, XCircle, RefreshCw,
  Activity,
} from 'lucide-react';
import { Card } from '../ui/card';
import { Badge } from '../ui/badge';
import { activityService } from '../../../services/activity.service';
import type { ActivityEntry } from '../../../services/activity.service';

// --- Config maps ---

const RESOURCE_ICON: Record<string, typeof Activity> = {
  audits:         ClipboardList,
  reports:        FileText,
  findings:       AlertTriangle,
  chat:           MessageSquare,
  authentication: LogIn,
  users:          User,
};

const ACTION_LABEL: Record<string, string> = {
  create:             'created',
  update:             'updated',
  delete:             'deleted',
  read:               'viewed',
  list:               'listed',
  submit:             'submitted for approval',
  approve:            'approved',
  reject:             'rejected',
  resolve:            'resolved',
  close:              'closed',
  login:              'logged in',
  logout:             'logged out',
  login_failed:       'failed login attempt',
  unauthorized_access:'unauthorised access attempt',
  access_hr:          'accessed HR audits',
  access_finance:     'accessed Finance audits',
  create_user:        'created user',
  deactivate:         'deactivated user',
  activate:           'activated user',
  reset_password:     'reset password',
  view_pending_approvals: 'viewed pending approvals',
};

const RESOURCE_LABEL: Record<string, string> = {
  audits:         'audit',
  reports:        'report',
  findings:       'finding',
  chat:           'chat',
  authentication: 'auth',
  users:          'user',
};

function relativeTime(iso: string): string {
  const diff = Math.floor((Date.now() - new Date(iso).getTime()) / 1000);
  if (diff < 60)   return `${diff}s ago`;
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400)return `${Math.floor(diff / 3600)}h ago`;
  return `${Math.floor(diff / 86400)}d ago`;
}

function entryLabel(entry: ActivityEntry): string {
  const action = ACTION_LABEL[entry.action] ?? entry.action.replace(/_/g, ' ');
  const resource = RESOURCE_LABEL[entry.resourceType] ?? entry.resourceType;

  // Include audit code/name from details if available
  const code = entry.details?.audit_code ?? entry.details?.audit_id ?? '';
  const suffix = code ? ` (${code})` : '';

  return `${action} ${resource}${suffix}`.trim();
}

// ---

interface ActivityFeedProps {
  pollIntervalMs?: number;
}

export function ActivityFeed({ pollIntervalMs = 30_000 }: ActivityFeedProps) {
  const [entries, setEntries] = useState<ActivityEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

  const load = useCallback(async () => {
    try {
      const res = await activityService.list({ limit: 20 });
      setEntries(res.activity);
      setLastUpdated(new Date());
    } catch {
      // silent — don't clear existing entries on poll failure
    } finally {
      setLoading(false);
    }
  }, []);

  // Initial load
  useEffect(() => { load(); }, [load]);

  // Poll
  useEffect(() => {
    const id = setInterval(load, pollIntervalMs);
    return () => clearInterval(id);
  }, [load, pollIntervalMs]);

  return (
    <Card className="p-6 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <Activity className="w-4 h-4 text-[#003087]" />
          <h3 className="font-semibold text-[#003087]">Activity Feed</h3>
        </div>
        <button
          onClick={load}
          className="p-1 rounded hover:bg-gray-100 transition-colors"
          title="Refresh"
        >
          <RefreshCw className="w-3.5 h-3.5 text-muted-foreground" />
        </button>
      </div>

      {/* Entries */}
      <div className="space-y-1 max-h-[320px] overflow-y-auto pr-1">
        {loading ? (
          <div className="space-y-2">
            {Array.from({ length: 5 }).map((_, i) => (
              <div key={i} className="flex items-center gap-3 p-2 animate-pulse">
                <div className="w-7 h-7 rounded-full bg-gray-200 flex-shrink-0" />
                <div className="flex-1 space-y-1">
                  <div className="h-3 bg-gray-200 rounded w-3/4" />
                  <div className="h-2.5 bg-gray-100 rounded w-1/3" />
                </div>
              </div>
            ))}
          </div>
        ) : entries.length === 0 ? (
          <p className="text-sm text-muted-foreground text-center py-6">No activity yet</p>
        ) : (
          entries.map(entry => {
            const Icon = RESOURCE_ICON[entry.resourceType] ?? Activity;
            const iconColor = entry.success ? '#003087' : '#E31E24';
            const bgColor   = entry.success ? '#003087' : '#E31E24';

            return (
              <div
                key={entry.id}
                className="flex items-start gap-3 p-2 rounded-lg hover:bg-gray-50 transition-colors"
              >
                {/* Icon */}
                <div
                  className="w-7 h-7 rounded-full flex items-center justify-center flex-shrink-0 mt-0.5"
                  style={{ backgroundColor: `${bgColor}15` }}
                >
                  {entry.success
                    ? <Icon className="w-3.5 h-3.5" style={{ color: iconColor }} />
                    : <XCircle className="w-3.5 h-3.5 text-[#E31E24]" />
                  }
                </div>

                {/* Text */}
                <div className="flex-1 min-w-0">
                  <p className="text-xs text-gray-800 leading-snug">
                    <span className="font-medium">{entry.username ?? 'System'}</span>
                    {' '}{entryLabel(entry)}
                  </p>
                  <p className="text-[10px] text-muted-foreground mt-0.5">
                    {relativeTime(entry.timestamp)}
                    {!entry.success && entry.errorMessage && (
                      <span className="ml-1 text-[#E31E24]">· {entry.errorMessage}</span>
                    )}
                  </p>
                </div>

                {/* Success badge — only show on failures */}
                {!entry.success && (
                  <Badge variant="outline" className="text-[10px] text-[#E31E24] border-red-200 bg-red-50 flex-shrink-0">
                    Failed
                  </Badge>
                )}
              </div>
            );
          })
        )}
      </div>

      {/* Footer */}
      {lastUpdated && (
        <p className="text-[10px] text-muted-foreground mt-3 pt-2 border-t border-gray-100">
          Updated {relativeTime(lastUpdated.toISOString())}
          <span className="ml-2 inline-flex items-center gap-1">
            <span className="w-1.5 h-1.5 rounded-full bg-[#00A651] animate-pulse inline-block" />
            Live
          </span>
        </p>
      )}
    </Card>
  );
}
