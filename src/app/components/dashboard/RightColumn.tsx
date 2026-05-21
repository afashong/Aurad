import {
  FolderOpen,
  Shield,
  Calendar,
  Lock,
  FileText,
  BookOpen,
  FileSpreadsheet,
} from 'lucide-react';
import { Card } from '../ui/card';
import { Badge } from '../ui/badge';
import { Button } from '../ui/button';
import { Avatar, AvatarFallback } from '../ui/avatar';
import { ActivityFeed } from './ActivityFeed';
import { integrationService } from '../../../services/integration.service';
import { userService } from '../../../services/user.service';
import { useState, useEffect } from 'react';

interface RightColumnProps {
  user?: any;
  setActiveNav?: (nav: string) => void;
  onOpenChat?: () => void;
}

export function RightColumn({ user, setActiveNav, onOpenChat }: RightColumnProps) {
  type ExternalItem = { name: string; desc: string; icon: any; badge: number; color: string; url: string; sso?: 'aderm' | 'prerat' | 'arat' | 'forma'; nav?: never };
  type InternalItem = { name: string; desc: string; icon: any; badge: number; color: string; nav: string; url?: never; sso?: never };
  type QuickLaunchItem = ExternalItem | InternalItem;

  const quickLaunchItems: QuickLaunchItem[] = [
    { name: 'ADERM', desc: 'Document Management', icon: FolderOpen, badge: 0, color: '#003087', url: import.meta.env.VITE_ADERM_URL || '', sso: 'aderm' },
    { name: 'PreRat', desc: 'Pre-Risk Assessment', icon: Shield, badge: 0, color: '#00A651', url: import.meta.env.VITE_PRERAT_URL || '', sso: 'prerat' },
    { name: 'Forma', desc: 'ECAP Generation', icon: FileSpreadsheet, badge: 0, color: '#6C757D', url: import.meta.env.VITE_FORMA_URL || '', sso: 'forma' },
    { name: 'ARat', desc: 'Annual Risk Assessment', icon: Calendar, badge: 0, color: '#D4AF37', url: import.meta.env.VITE_ARAT_URL || '', sso: 'arat' },
    { name: 'Policy Library', desc: 'Policies & Standards', icon: BookOpen, badge: 0, color: '#003087', nav: 'policy-library' },
    { name: 'Evidence Vault', desc: 'Secure Evidence Storage', icon: Lock, badge: 0, color: '#E31E24', nav: 'evidence-vault' },
  ];

  const handleQuickLaunch = async (item: QuickLaunchItem) => {
    if (item.url !== undefined) {
      if (item.sso) {
        // Use SSO with automatic fallback to direct URL on failure
        try {
          await integrationService.openExternalApp(item.sso);
        } catch {
          // openExternalApp already handles fallback internally
        }
      } else if (item.url) {
        window.open(item.url, '_blank', 'noopener,noreferrer');
      }
    } else {
      setActiveNav?.(item.nav);
    }
  };

  const [teamMembers, setTeamMembers] = useState<any[]>([]);
  const [teamLoading, setTeamLoading] = useState(true);

  useEffect(() => {
    userService.getTeam()
      .then(res => { if (res.data?.users) setTeamMembers(res.data.users); })
      .finally(() => setTeamLoading(false));
  }, []);

  const getInitials = (firstName: string, lastName: string) =>
    `${firstName?.[0] ?? ''}${lastName?.[0] ?? ''}`.toUpperCase();

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'available': return '#00A651';
      case 'busy': return '#D4AF37';
      case 'away': return '#6C757D';
      case 'on-audit': return '#003087';
      default: return '#6C757D';
    }
  };

  const getStatusLabel = (status: string) => {
    return status.split('-').map(word => word.charAt(0).toUpperCase() + word.slice(1)).join(' ');
  };

  return (
    <div className="space-y-6">
      {/* Quick Launch Pad */}
      <Card className="p-6 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
        <h3 className="font-semibold text-[#003087] mb-4">Quick Launch</h3>
        <div className="grid grid-cols-2 gap-3">
          {quickLaunchItems.map((item, idx) => {
            const isExternal = item.url !== undefined;
            const isDisabled = isExternal && !item.url;
            return (
              <button
                key={idx}
                onClick={() => handleQuickLaunch(item)}
                disabled={isDisabled}
                title={isDisabled ? `${item.name} URL not configured` : isExternal ? `Open ${item.name} in new tab` : item.desc}
                className={`aspect-square p-3 bg-white border-2 border-gray-200 rounded-lg transition-all group relative flex flex-col items-center justify-center text-center
                  ${isDisabled ? 'opacity-40 cursor-not-allowed' : 'hover:border-[#003087] hover:shadow-md cursor-pointer'}`}
              >
                {item.badge > 0 && (
                  <Badge className="absolute -top-2 -right-2 bg-[#E31E24]">{item.badge}</Badge>
                )}
                {isExternal && !isDisabled && (
                  <span className="absolute top-1.5 right-1.5 w-1.5 h-1.5 rounded-full bg-[#00A651]" title="External app" />
                )}
                <div
                  className="w-9 h-9 rounded-lg flex items-center justify-center mb-2 transition-all"
                  style={{ backgroundColor: `${item.color}15` }}
                >
                  <item.icon className="w-4 h-4 transition-colors" style={{ color: item.color }} />
                </div>
                <h4 className="text-xs font-semibold text-foreground group-hover:text-[#003087] transition-colors leading-tight">
                  {item.name}
                </h4>
              </button>
            );
          })}
        </div>
      </Card>

      {/* Team Availability */}
      <Card className="p-6 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
        <h3 className="font-semibold text-[#003087] mb-4">Your Team Right Now</h3>
        <div className="space-y-3">
          {teamLoading && (
            <div className="space-y-3">
              {[1,2,3].map(i => (
                <div key={i} className="flex items-center gap-3 p-2 animate-pulse">
                  <div className="w-10 h-10 rounded-full bg-gray-200 flex-shrink-0" />
                  <div className="flex-1 space-y-1.5">
                    <div className="h-3 bg-gray-200 rounded w-3/4" />
                    <div className="h-2.5 bg-gray-100 rounded w-1/2" />
                  </div>
                </div>
              ))}
            </div>
          )}
          {!teamLoading && teamMembers.length === 0 && (
            <p className="text-xs text-muted-foreground text-center py-4">No teammates found in your department.</p>
          )}
          {!teamLoading && teamMembers.map((member, idx) => (
            <div key={idx} className="flex items-center gap-3 p-2 rounded-lg hover:bg-gray-50 transition-colors">
              <Avatar className="w-10 h-10 border-2" style={{ borderColor: getStatusColor(member.status) }}>
                <AvatarFallback
                  className="text-sm"
                  style={{
                    backgroundColor: `${getStatusColor(member.status)}15`,
                    color: getStatusColor(member.status)
                  }}
                >
                  {getInitials(member.firstName, member.lastName)}
                </AvatarFallback>
              </Avatar>
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-foreground">{member.firstName} {member.lastName}</p>
                <div className="flex items-center gap-1.5">
                  <div
                    className="w-2 h-2 rounded-full"
                    style={{ backgroundColor: getStatusColor(member.status) }}
                  />
                  <span className="text-xs text-muted-foreground">
                    {getStatusLabel(member.status)}
                  </span>
                </div>
              </div>
            </div>
          ))}
        </div>
        <Button variant="link" className="w-full mt-3 text-[#003087] p-0" onClick={() => setActiveNav?.('timeline')}>
          View Full Schedule →
        </Button>
        <p className="text-xs text-muted-foreground italic mt-2 p-2 bg-blue-50 rounded">
          * Integrates with Annual Risk Assessment for planning
        </p>
      </Card>

      {/* Live Activity Feed */}
      <ActivityFeed />
    </div>
  );
}
