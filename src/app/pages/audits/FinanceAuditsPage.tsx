import { DollarSign, FileText, Calendar, User, TrendingUp, AlertTriangle, Loader2 } from 'lucide-react';
import { Badge } from '../../components/ui/badge';
import { Button } from '../../components/ui/button';
import { useAuth } from '../../../contexts/AuthContext';
import { api } from '../../../services/api';
import { useEffect, useState } from 'react';

interface Audit {
  id: string;
  code: string;
  name: string;
  status: string;
  phase: string;
  progress: number;
  assigned_to?: string;
  risk_level?: string;
  start_date?: string;
  target_date?: string;
  findings_count?: number;
  department?: string;
}

export const FinanceAuditsPage = () => {
  const { user } = useAuth();
  const [audits, setAudits] = useState<Audit[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fetchAudits = async () => {
      try {
        setLoading(true);
        const response = await api.get<{ audits: Audit[] }>('/audits/finance');
        if (response.data?.audits) {
          setAudits(response.data.audits);
        }
      } catch (err) {
        setError('Failed to load Finance audits');
      } finally {
        setLoading(false);
      }
    };
    fetchAudits();
  }, []);

  if (loading) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-gray-50 to-gray-100 p-6 flex items-center justify-center">
        <div className="text-center">
          <Loader2 className="w-8 h-8 animate-spin text-[#003087] mx-auto mb-4" />
          <p className="text-muted-foreground">Loading Finance Audits...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-gray-50 to-gray-100 p-6 flex items-center justify-center">
        <div className="text-center text-red-500">{error}</div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-50 to-gray-100 p-6">
      <div className="mb-8">
        <div className="flex items-center gap-3 mb-2">
          <div className="w-12 h-12 rounded-xl bg-[#E31E24]/10 flex items-center justify-center">
            <DollarSign className="w-6 h-6 text-[#E31E24]" />
          </div>
          <div>
            <h1 className="text-3xl font-bold text-[#003087]">Finance Audits</h1>
            <p className="text-sm text-muted-foreground">Restricted access - Audit Head & Super Admin only</p>
          </div>
        </div>
        <div className="flex items-center gap-2 mt-4">
          <Badge className="bg-[#E31E24]">Restricted</Badge>
          <Badge variant="outline" className="border-[#003087] text-[#003087]">{audits.length} Audits</Badge>
        </div>
      </div>

      <div className="grid grid-cols-4 gap-4 mb-6">
        <div className="p-4 bg-white border border-gray-200 rounded-lg">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm text-muted-foreground">Total Finance Audits</span>
            <FileText className="w-4 h-4 text-[#003087]" />
          </div>
          <p className="text-2xl font-bold text-[#003087]">{audits.length}</p>
        </div>

        <div className="p-4 bg-white border border-gray-200 rounded-lg">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm text-muted-foreground">In Progress</span>
            <TrendingUp className="w-4 h-4 text-[#FDB71A]" />
          </div>
          <p className="text-2xl font-bold text-[#FDB71A]">
            {audits.filter(a => a.status === 'fieldwork' || a.status === 'planning').length}
          </p>
        </div>

        <div className="p-4 bg-white border border-gray-200 rounded-lg">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm text-muted-foreground">High Risk</span>
            <AlertTriangle className="w-4 h-4 text-[#E31E24]" />
          </div>
          <p className="text-2xl font-bold text-[#E31E24]">
            {audits.filter(a => a.risk_level === 'high').length}
          </p>
        </div>

        <div className="p-4 bg-white border border-gray-200 rounded-lg">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm text-muted-foreground">Total Findings</span>
            <FileText className="w-4 h-4 text-[#E31E24]" />
          </div>
          <p className="text-2xl font-bold text-[#E31E24]">
            {audits.reduce((sum, a) => sum + (a.findings_count || 0), 0)}
          </p>
        </div>
      </div>

      {audits.length === 0 ? (
        <div className="p-12 bg-white border border-gray-200 rounded-lg text-center">
          <DollarSign className="w-12 h-12 text-gray-300 mx-auto mb-4" />
          <p className="text-muted-foreground">No Finance audits found</p>
        </div>
      ) : (
        <div className="space-y-4">
          {audits.map((audit) => (
            <div key={audit.id} className="p-6 bg-white border-2 border-[#E31E24]/20 rounded-lg hover:border-[#E31E24]/40 transition-all">
              <div className="flex items-start justify-between mb-4">
                <div className="flex-1">
                  <div className="flex items-center gap-3 mb-2">
                    <h3 className="text-xl font-semibold text-[#003087]">{audit.name}</h3>
                    <Badge className="bg-[#E31E24]">Finance Restricted</Badge>
                    <Badge className={
                      audit.status === 'completed' ? 'bg-[#00A651]' :
                      audit.status === 'reporting' ? 'bg-[#FDB71A]' :
                      'bg-[#003087]'
                    }>
                      {audit.status.charAt(0).toUpperCase() + audit.status.slice(1)}
                    </Badge>
                  </div>
                  <p className="text-sm text-muted-foreground mb-2">{audit.code}{audit.department ? ` • ${audit.department}` : ''}</p>
                  <div className="flex items-center gap-4 text-sm text-muted-foreground">
                    {audit.assigned_to && (
                      <div className="flex items-center gap-2">
                        <User className="w-4 h-4" />
                        <span>{audit.assigned_to}</span>
                      </div>
                    )}
                    {audit.start_date && audit.target_date && (
                      <div className="flex items-center gap-2">
                        <Calendar className="w-4 h-4" />
                        <span>{audit.start_date} - {audit.target_date}</span>
                      </div>
                    )}
                  </div>
                </div>
                <div className="flex gap-2">
                  <Button variant="outline" className="border-[#003087] text-[#003087]">
                    View Details
                  </Button>
                  <Button className="bg-[#003087] text-white">
                    Manage
                  </Button>
                </div>
              </div>

              <div className="mb-2">
                <div className="flex items-center justify-between text-sm mb-1">
                  <span className="text-muted-foreground">{audit.phase}</span>
                  <span className="font-semibold text-[#003087]">{audit.progress}%</span>
                </div>
                <div className="w-full bg-gray-200 rounded-full h-2">
                  <div
                    className="bg-[#003087] h-2 rounded-full transition-all"
                    style={{ width: `${audit.progress}%` }}
                  />
                </div>
              </div>

              {audit.risk_level && (
                <div className="mt-3">
                  <Badge
                    variant="outline"
                    className={
                      audit.risk_level === 'high' ? 'border-[#E31E24] text-[#E31E24]' :
                      audit.risk_level === 'medium' ? 'border-[#FDB71A] text-[#FDB71A]' :
                      'border-[#00A651] text-[#00A651]'
                    }
                  >
                    Risk: {audit.risk_level.charAt(0).toUpperCase() + audit.risk_level.slice(1)}
                  </Badge>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
