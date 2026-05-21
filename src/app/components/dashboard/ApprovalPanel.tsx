/**
 * ApprovalPanel Component
 * Handles dual approval (Auditor + Audit Head) for audit stages
 */
import { useState, useEffect } from 'react';
import { 
  CheckCircle, XCircle, Clock, User, Shield, 
  AlertTriangle, Loader2, MessageSquare 
} from 'lucide-react';
import { Button } from '../ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../ui/card';
import { Badge } from '../ui/badge';
import { Alert, AlertDescription, AlertTitle } from '../ui/alert';
import { Textarea } from '../ui/textarea';
import { meetingService, type Approval, type AuditStage } from '../../../services/meeting.service';
import { useToast } from '../../../hooks/use-toast';

interface ApprovalPanelProps {
  auditId: string;
  currentStage: AuditStage;
  auditorId?: string;
  auditHeadId?: string;
  onApprovalChange?: () => void;
}

export function ApprovalPanel({ 
  auditId, 
  currentStage,
  auditorId,
  auditHeadId,
  onApprovalChange 
}: ApprovalPanelProps) {
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [comment, setComment] = useState('');
  const [checkingApproval, setCheckingApproval] = useState(false);
  const [approvalStatus, setApprovalStatus] = useState<{
    hasRequiredApprovals: boolean;
    auditorApproved: boolean;
    createdByApproved: boolean;
    approverIds: string[];
    approvalsReceived: number;
  } | null>(null);
  const { toast } = useToast();

  useEffect(() => {
    loadApprovals();
    checkApprovalStatus();
  }, [auditId, currentStage]);

  const loadApprovals = async () => {
    try {
      const response = await meetingService.listApprovals(auditId, currentStage);
      if (response.data) {
        setApprovals(response.data.approvals || []);
      }
    } catch (err) {
      console.error('Failed to load approvals:', err);
    } finally {
      setLoading(false);
    }
  };

  const checkApprovalStatus = async () => {
    setCheckingApproval(true);
    try {
      const response = await meetingService.checkStageApproval(auditId, currentStage);
      if (response.data) {
        setApprovalStatus(response.data);
      }
    } catch (err) {
      console.error('Failed to check approval status:', err);
    } finally {
      setCheckingApproval(false);
    }
  };

  const handleApprove = async () => {
    setSubmitting(true);
    try {
      await meetingService.requestApproval(auditId, currentStage, comment);
      await checkApprovalStatus();
      await loadApprovals();
      toast({
        title: 'Approval submitted',
        description: 'Your approval has been recorded',
      });
      onApprovalChange?.();
    } catch (err) {
      toast({
        title: 'Error',
        description: 'Failed to submit approval',
        variant: 'destructive',
      });
    } finally {
      setSubmitting(false);
    }
  };

  const stageLabels: Record<AuditStage, string> = {
    pre_scoping: 'Pre-Scoping',
    pre_engagement: 'Pre-Engagement',
    document_request: 'Document Request',
    kickoff: 'Kickoff',
    fieldwork: 'Fieldwork',
    findings: 'Findings',
    discussions: 'Discussions',
    report: 'Report',
    ecap: 'ECAP',
    completed: 'Completed',
  };

  const myApproval = approvals.find(a => a.status === 'approved');
  const hasApproved = !!myApproval;

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Shield className="w-5 h-5" />
          Stage Approval
        </CardTitle>
        <CardDescription>
          {stageLabels[currentStage] || currentStage} - Dual approval required
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {/* Approval Status */}
        {checkingApproval ? (
          <div className="flex items-center gap-2 text-muted-foreground">
            <Loader2 className="w-4 h-4 animate-spin" />
            <span className="text-sm">Checking approval status...</span>
          </div>
        ) : approvalStatus && (
          <div className="space-y-3">
            {/* Status Badges */}
            <div className="flex gap-2">
              <Badge variant={approvalStatus.auditorApproved ? 'default' : 'outline'} className="gap-1">
                <User className="w-3 h-3" />
                Auditor: {approvalStatus.auditorApproved ? 'Approved' : 'Pending'}
              </Badge>
              <Badge variant={approvalStatus.createdByApproved ? 'default' : 'outline'} className="gap-1">
                <Shield className="w-3 h-3" />
                Audit Head: {approvalStatus.createdByApproved ? 'Approved' : 'Pending'}
              </Badge>
            </div>

            {/* Overall Status */}
            {approvalStatus.hasRequiredApprovals ? (
              <Alert className="bg-green-50 border-green-200">
                <CheckCircle className="h-4 w-4 text-green-600" />
                <AlertTitle className="text-green-800">Stage Approved</AlertTitle>
                <AlertDescription className="text-green-700">
                  Both required approvals have been received. You can proceed to the next stage.
                </AlertDescription>
              </Alert>
            ) : (
              <Alert className="bg-yellow-50 border-yellow-200">
                <Clock className="h-4 w-4 text-yellow-600" />
                <AlertTitle className="text-yellow-800">Approval Pending</AlertTitle>
                <AlertDescription className="text-yellow-700">
                  {approvalStatus.approverIds?.length || 0} of 2 required approvals received
                </AlertDescription>
              </Alert>
            )}
          </div>
        )}

        {/* Approval List */}
        {approvals.length > 0 && (
          <div className="space-y-2">
            <h4 className="text-sm font-medium">Approval History</h4>
            {approvals.map((approval) => (
              <div 
                key={approval.id} 
                className="flex items-center justify-between p-2 bg-muted rounded-md"
              >
                <div className="flex items-center gap-2">
                  {approval.status === 'approved' ? (
                    <CheckCircle className="w-4 h-4 text-green-600" />
                  ) : approval.status === 'rejected' ? (
                    <XCircle className="w-4 h-4 text-red-600" />
                  ) : (
                    <Clock className="w-4 h-4 text-yellow-600" />
                  )}
                  <span className="text-sm">{approval.approverId}</span>
                </div>
                <Badge variant={approval.status === 'approved' ? 'default' : 'outline'}>
                  {approval.status}
                </Badge>
              </div>
            ))}
          </div>
        )}

        {/* Submit Approval */}
        {!hasApproved && (
          <div className="space-y-3 pt-4 border-t">
            <Textarea
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              placeholder="Add approval comments (optional)..."
              className="min-h-[80px]"
            />
            <Button 
              onClick={handleApprove} 
              disabled={submitting}
              className="w-full"
            >
              {submitting ? (
                <Loader2 className="w-4 h-4 mr-2 animate-spin" />
              ) : (
                <CheckCircle className="w-4 h-4 mr-2" />
              )}
              Submit Approval
            </Button>
          </div>
        )}

        {/* Already Approved */}
        {hasApproved && (
          <Alert>
            <CheckCircle className="h-4 w-4" />
            <AlertTitle>You have approved this stage</AlertTitle>
            <AlertDescription>
              Thank you for your approval. Please wait for the other approver.
            </AlertDescription>
          </Alert>
        )}
      </CardContent>
    </Card>
  );
}

export default ApprovalPanel;