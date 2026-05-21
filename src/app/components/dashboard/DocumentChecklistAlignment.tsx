/**
 * DocumentChecklistAlignment Component
 * Shows alignment between uploaded documents and checklist controls
 */
import { useState, useEffect } from 'react';
import { 
  FileCheck, Link2, AlertCircle, CheckCircle, XCircle,
  Loader2, RefreshCw, Eye, FileText 
} from 'lucide-react';
import { Button } from '../ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../ui/card';
import { Badge } from '../ui/badge';
import { Progress } from '../ui/progress';
import { Alert, AlertDescription, AlertTitle } from '../ui/alert';
import { api } from '../../../services';
import { useToast } from '../../../hooks/use-toast';

interface Document {
  id: string;
  filename: string;
  documentType: string;
  status: string;
}

interface ChecklistItem {
  id: string;
  description: string;
  reference: string;
  type: string;
}

interface AlignmentResult {
  documentId: string;
  documentName: string;
  matchedControls: string[];
  coverage: number;
  gaps: string[];
}

interface DocumentChecklistAlignmentProps {
  auditId: string;
}

export function DocumentChecklistAlignment({ auditId }: DocumentChecklistAlignmentProps) {
  const [loading, setLoading] = useState(true);
  const [analyzing, setAnalyzing] = useState(false);
  const [documents, setDocuments] = useState<Document[]>([]);
  const [alignments, setAlignments] = useState<AlignmentResult[]>([]);
  const [error, setError] = useState<string | null>(null);
  const { toast } = useToast();

  useEffect(() => {
    loadDocuments();
  }, [auditId]);

  const loadDocuments = async () => {
    try {
      const response = await api.get('/documents', { audit_id: auditId });
      if (response.data) {
        setDocuments(response.data.documents || []);
      }
    } catch (err) {
      console.error('Failed to load documents:', err);
    } finally {
      setLoading(false);
    }
  };

  const analyzeAlignment = async () => {
    setAnalyzing(true);
    setError(null);
    
    try {
      const response = await api.post(`/fieldwork/analyze/batch/${auditId}`);
      
      if (response.data?.results) {
        // Transform backend response to frontend format
        const results: AlignmentResult[] = response.data.results.map((item: any) => {
          const analysis = item.result || {};
          return {
            documentId: item.documentId,
            documentName: documents.find(d => d.id === item.documentId)?.filename || 'Unknown',
            matchedControls: analysis.matchedControls || [],
            coverage: analysis.coverage || 0,
            gaps: analysis.gaps || [],
          };
        });
        setAlignments(results);
        
        toast({
          title: 'Analysis complete',
          description: `Analyzed ${documents.length} documents`,
        });
      } else {
        setError('Analysis returned no results');
      }
    } catch (err) {
      setError('Failed to analyze document-checklist alignment');
    } finally {
      setAnalyzing(false);
    }
  };

  const getStatusIcon = (coverage: number) => {
    if (coverage >= 80) return <CheckCircle className="w-5 h-5 text-green-500" />;
    if (coverage >= 50) return <AlertCircle className="w-5 h-5 text-yellow-500" />;
    return <XCircle className="w-5 h-5 text-red-500" />;
  };

  const coverageColor = (coverage: number) => {
    if (coverage >= 80) return 'bg-green-500';
    if (coverage >= 50) return 'bg-yellow-500';
    return 'bg-red-500';
  };

  // Calculate overall coverage
  const overallCoverage = alignments.length > 0
    ? Math.round(alignments.reduce((acc, a) => acc + a.coverage, 0) / alignments.length)
    : 0;

  // Calculate matched vs total controls
  const totalGaps = alignments.reduce((acc, a) => acc + a.gaps.length, 0);

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Link2 className="w-5 h-5" />
          Document-Checklist Alignment
        </CardTitle>
        <CardDescription>
          See how your documents map to checklist controls
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {/* Analyze Button */}
        <Button 
          onClick={analyzeAlignment} 
          disabled={analyzing || documents.length === 0}
          className="w-full"
        >
          {analyzing ? (
            <Loader2 className="w-4 h-4 mr-2 animate-spin" />
          ) : (
            <RefreshCw className="w-4 h-4 mr-2" />
          )}
          {analyzing ? 'Analyzing...' : 'Analyze Alignment'}
        </Button>

        {/* Summary Stats */}
        {alignments.length > 0 && (
          <div className="grid grid-cols-3 gap-4">
            <div className="text-center p-3 bg-muted rounded-lg">
              <div className="text-2xl font-bold">{overallCoverage}%</div>
              <div className="text-xs text-muted-foreground">Coverage</div>
            </div>
            <div className="text-center p-3 bg-muted rounded-lg">
              <div className="text-2xl font-bold">{documents.length}</div>
              <div className="text-xs text-muted-foreground">Documents</div>
            </div>
            <div className="text-center p-3 bg-muted rounded-lg">
              <div className="text-2xl font-bold text-red-600">{totalGaps}</div>
              <div className="text-xs text-muted-foreground">Gaps</div>
            </div>
          </div>
        )}

        {/* Error */}
        {error && (
          <Alert variant="destructive">
            <AlertCircle className="h-4 w-4" />
            <AlertTitle>Error</AlertTitle>
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}

        {/* No Documents */}
        {!loading && documents.length === 0 && (
          <div className="text-center py-8 text-muted-foreground">
            <FileText className="w-8 h-8 mx-auto mb-2 opacity-50" />
            <p>No documents uploaded yet</p>
            <p className="text-sm">Upload documents to see alignment analysis</p>
          </div>
        )}

        {/* Alignment Results */}
        {alignments.length > 0 && (
          <div className="space-y-3">
            <h4 className="text-sm font-medium">Document Analysis</h4>
            {alignments.map((alignment, index) => (
              <div 
                key={index}
                className="p-3 border rounded-lg space-y-2"
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    {getStatusIcon(alignment.coverage)}
                    <span className="font-medium text-sm">{alignment.documentName}</span>
                  </div>
                  <Badge variant="outline">
                    {Math.round(alignment.coverage)}%
                  </Badge>
                </div>
                
                <Progress value={alignment.coverage} className="h-2" />
                
                <div className="flex flex-wrap gap-1">
                  {alignment.matchedControls.map((control, i) => (
                    <Badge key={i} variant="secondary" className="text-xs">
                      {control}
                    </Badge>
                  ))}
                </div>
                
                {alignment.gaps.length > 0 && (
                  <div className="pt-2 border-t">
                    <span className="text-xs text-muted-foreground">Missing:</span>
                    <div className="flex flex-wrap gap-1 mt-1">
                      {alignment.gaps.map((gap, i) => (
                        <Badge key={i} variant="destructive" className="text-xs">
                          {gap}
                        </Badge>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}

        {/* Document List */}
        {alignments.length === 0 && documents.length > 0 && !analyzing && (
          <div className="space-y-2">
            <h4 className="text-sm font-medium">Uploaded Documents</h4>
            {documents.map((doc) => (
              <div 
                key={doc.id}
                className="flex items-center justify-between p-2 bg-muted rounded"
              >
                <div className="flex items-center gap-2">
                  <FileText className="w-4 h-4 text-muted-foreground" />
                  <span className="text-sm">{doc.filename}</span>
                </div>
                <Badge variant="outline">{doc.documentType}</Badge>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}

export default DocumentChecklistAlignment;