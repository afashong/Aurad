import { MessageSquare, Clock, Settings, Activity, Database, Server, Lightbulb, MessageCircle, CheckSquare, FileText, BookOpen, AlertTriangle } from 'lucide-react';
import { Badge } from '../ui/badge';
import { Progress } from '../ui/progress';
import { Button } from '../ui/button';
import { Card } from '../ui/card';
import { useState, useEffect } from 'react';
import { UserRole } from '../../../types/auth';
import type { User } from '../../../types/auth';
import { aiService } from '../../../services/ai.service';
import type { AgentStatus } from '../../../services/ai.service';
import { api } from '../../../services/api';

interface LeftColumnProps {
  user: User | null;
  setActiveNav?: (nav: string) => void;
  onOpenChat?: () => void;
}

const AGENT_COLORS: Record<string, string> = {
  risk_analyzer:       '#00A651',
  compliance_checker:  '#003087',
  document_classifier: '#D4AF37',
  evidence_synthesizer:'#6C757D',
  report_generator:    '#E31E24',
};

export function LeftColumn({ user, setActiveNav, onOpenChat }: LeftColumnProps) {
  const canConfigureAgents = user && user.role === UserRole.SUPER_ADMIN;

  const [agents, setAgents] = useState<AgentStatus[]>([]);
  const [agentsLoading, setAgentsLoading] = useState(true);
  const [sysHealth, setSysHealth] = useState<any>(null);
  const [recentChats, setRecentChats] = useState<any[]>([]);
  const [chatsLoading, setChatsLoading] = useState(true);

  useEffect(() => {
    aiService.getAgentStatuses()
      .then(res => { if (res.agents) setAgents(res.agents); })
      .catch(() => {})
      .finally(() => setAgentsLoading(false));

    // Refresh every 30s to pick up task changes
    const interval = setInterval(() => {
      aiService.getAgentStatuses()
        .then(res => { if (res.agents) setAgents(res.agents); })
        .catch(() => {});
    }, 30_000);

    // Super admin: fetch system health
    if (user?.role === UserRole.SUPER_ADMIN) {
      api.get<any>('/system/health')
        .then(res => { if (res.data) setSysHealth(res.data); })
        .catch(() => {});
    }

    return () => clearInterval(interval);
  }, [user?.role]);

  // Fetch recent chat history
  useEffect(() => {
    api.get<any>('/chat/history')
      .then(res => {
        if (res.data?.conversations) {
          setRecentChats(res.data.conversations.slice(0, 5));
        }
      })
      .catch(() => {})
      .finally(() => setChatsLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      {/* AI Command Center */}
      <Card className="p-6 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
        <div className="flex items-center gap-2 mb-4">
          <MessageSquare className="w-5 h-5 text-[#003087]" />
          <h3 className="font-semibold text-[#003087]">AI Command Center</h3>
        </div>

        <div className="space-y-2">
          <p className="text-xs font-medium text-muted-foreground mb-2">Recent Conversations</p>
          {chatsLoading && (
            <div className="space-y-2">
              {[1, 2, 3].map(i => (
                <div key={i} className="p-2 bg-gray-50 rounded-lg animate-pulse">
                  <div className="h-3 bg-gray-200 rounded w-3/4 mb-1" />
                  <div className="h-2 bg-gray-100 rounded w-1/2" />
                </div>
              ))}
            </div>
          )}
          {!chatsLoading && recentChats.length === 0 && (
            <p className="text-xs text-muted-foreground text-center py-4">No recent conversations. Start a chat to see it here.</p>
          )}
          {!chatsLoading && recentChats.map((chat, idx) => (
            <div
              key={idx}
              className="p-2 bg-gray-50 rounded-lg hover:bg-gray-100 cursor-pointer transition-colors group"
              onClick={() => onOpenChat?.()}
            >
              <p className="text-sm text-foreground group-hover:text-[#003087] line-clamp-1">{chat.summary || chat.query || 'Conversation'}</p>
              <p className="text-xs text-muted-foreground flex items-center gap-1 mt-1">
                <Clock className="w-3 h-3" />
                {chat.updated_at ? new Date(chat.updated_at).toLocaleDateString() : 'Just now'}
              </p>
            </div>
          ))}
        </div>

        <Button variant="link" className="w-full mt-3 text-[#003087] p-0" onClick={() => onOpenChat?.()}>
          View All Chats →
        </Button>
      </Card>

      {/* Active Agents Status */}
      <Card className="p-6 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <Activity className="w-5 h-5 text-[#003087]" />
            <h3 className="font-semibold text-[#003087]">Active Agents</h3>
          </div>
          <span title="Go to Agent Management">
            <Settings
              className="w-4 h-4 text-muted-foreground cursor-pointer hover:text-[#003087] transition-colors"
              onClick={() => setActiveNav?.('agents')}
            />
          </span>
        </div>

        <div className="space-y-3">
          {agentsLoading && (
            <div className="space-y-2">
              {[1,2,3].map(i => (
                <div key={i} className="p-3 bg-gray-50 rounded-lg animate-pulse">
                  <div className="flex justify-between mb-1.5">
                    <div className="h-3 bg-gray-200 rounded w-1/2" />
                    <div className="h-3 bg-gray-100 rounded w-1/6" />
                  </div>
                  <div className="h-2.5 bg-gray-100 rounded w-2/3" />
                </div>
              ))}
            </div>
          )}
          {!agentsLoading && agents.map((agent) => {
            const color = AGENT_COLORS[agent.id] ?? '#6C757D';
            return (
              <div key={agent.id} className="p-3 bg-gray-50 rounded-lg hover:bg-gray-100 transition-colors">
                <div className="flex items-start justify-between mb-1">
                  <div className="flex items-center gap-2">
                    <div
                      className={`w-2 h-2 rounded-full ${agent.status === 'active' ? 'animate-pulse' : ''}`}
                      style={{ backgroundColor: color }}
                    />
                    <span className="text-sm font-medium">{agent.name}</span>
                  </div>
                  <Badge
                    variant="outline"
                    className="text-xs"
                    style={{ borderColor: color, color, backgroundColor: `${color}10` }}
                  >
                    {agent.status}
                  </Badge>
                </div>
                <p className="text-xs text-muted-foreground ml-4">{agent.activity}</p>
                {agent.progress != null && (
                  <Progress value={agent.progress} className="h-1 mt-2" />
                )}
              </div>
            );
          })}
        </div>

        {canConfigureAgents && (
          <Button variant="outline" size="sm" className="w-full mt-3" onClick={() => setActiveNav?.('system')}>
            Configure Agents
          </Button>
        )}
      </Card>

      {/* System Health Monitor */}
      <Card className="p-6 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
        <div className="flex items-center gap-2 mb-4">
          <Server className="w-5 h-5 text-[#003087]" />
          <h3 className="font-semibold text-[#003087]">System Health</h3>
        </div>

        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <div className="w-2 h-2 rounded-full bg-[#00A651] animate-pulse" />
              <span className="text-sm">Server Status</span>
            </div>
            <span className="text-sm font-medium text-[#00A651]">Operational</span>
          </div>

          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Database className="w-3 h-3 text-muted-foreground" />
              <span className="text-sm">Database</span>
            </div>
            <span className={`text-xs font-medium ${sysHealth?.postgres?.status === 'healthy' ? 'text-[#00A651]' : sysHealth ? 'text-[#E31E24]' : 'text-muted-foreground'}`}>
              {sysHealth?.postgres?.status === 'healthy' ? 'Connected' : sysHealth?.postgres?.status ? sysHealth.postgres.status : 'Operational'}
            </span>
          </div>

          <div className="p-2 bg-gray-50 rounded-lg">
            <div className="flex items-center justify-between mb-1">
              <span className="text-xs text-muted-foreground">Vector DB</span>
              <span className="text-xs font-medium">
                {sysHealth?.vectordb?.embeddings ? `${sysHealth.vectordb.embeddings} embeddings` : 'Operational'}
              </span>
            </div>
          </div>

          <div className="flex items-center justify-between pt-2 border-t border-gray-200">
            <span className="text-sm">Active Agents</span>
            <Badge className="bg-[#003087]">{agents.filter(a => a.status === 'active').length} active</Badge>
          </div>
        </div>
      </Card>

      {/* Learning & Support */}
      <Card className="p-6 bg-gradient-to-br from-[#003087]/5 to-[#00A651]/5 border border-[#003087]/20">
        <div className="flex items-center gap-2 mb-4">
          <Lightbulb className="w-5 h-5 text-[#D4AF37]" />
          <h3 className="font-semibold text-[#003087]">Learning & Support</h3>
        </div>

        <div className="space-y-2 mb-4">
          <div className="p-3 bg-white/60 rounded-lg border border-[#003087]/10">
            <div className="flex items-center gap-2 mb-1">
              <Badge className="bg-[#00A651] text-xs">New</Badge>
              <span className="text-sm font-medium">AI Agent Training</span>
            </div>
            <p className="text-xs text-muted-foreground">Learn how to optimize your agents</p>
          </div>
        </div>

        <div className="space-y-2">
          <button onClick={() => setActiveNav?.('findings')} className="w-full text-left text-sm text-[#003087] hover:underline flex items-center gap-2">
            <AlertTriangle className="w-4 h-4" />
            Findings tracker
          </button>
          <button onClick={() => setActiveNav?.('workflow-guide')} className="w-full text-left text-sm text-[#003087] hover:underline flex items-center gap-2">
            <CheckSquare className="w-4 h-4" />
            Workflow automation guide
          </button>
          <button onClick={() => setActiveNav?.('best-practices')} className="w-full text-left text-sm text-[#003087] hover:underline flex items-center gap-2">
            <FileText className="w-4 h-4" />
            Best practices library
          </button>
          <button onClick={() => setActiveNav?.('docs-faq')} className="w-full text-left text-sm text-[#003087] hover:underline flex items-center gap-2">
            <BookOpen className="w-4 h-4" />
            Documentation & FAQ
          </button>
        </div>

        <Button className="w-full mt-4 bg-[#003087] hover:bg-[#003087]/90" onClick={() => window.open('mailto:support@ecobank.com', '_self')}>
          <MessageCircle className="w-4 h-4 mr-2" />
          Contact Support
        </Button>
      </Card>
    </div>
  );
}
