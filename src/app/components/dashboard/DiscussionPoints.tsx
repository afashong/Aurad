/**
 * DiscussionPoints Component
 * Shows AI-generated smart discussion points for meetings
 */
import { useState, useEffect } from 'react';
import { 
  MessageSquare, Lightbulb, RefreshCw, Loader2, 
  ChevronDown, ChevronUp, AlertCircle 
} from 'lucide-react';
import { Button } from '../ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../ui/card';
import { Badge } from '../ui/badge';
import { Alert, AlertDescription, AlertTitle } from '../ui/alert';
import { 
  Collapsible, 
  CollapsibleContent, 
  CollapsibleTrigger 
} from '../ui/collapsible';
import { prescopingService, type DiscussionPoint, type RiskPrediction } from '../../../services/prescoping.service';
import { useToast } from '../../../hooks/use-toast';

interface DiscussionPointsProps {
  auditId: string;
  auditType: string;
  department?: string;
}

export function DiscussionPoints({ auditId, auditType, department }: DiscussionPointsProps) {
  const [loading, setLoading] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [discussionPoints, setDiscussionPoints] = useState<DiscussionPoint[]>([]);
  const [riskPredictions, setRiskPredictions] = useState<RiskPrediction[]>([]);
  const [recommendedScope, setRecommendedScope] = useState<string>('');
  const [openItems, setOpenItems] = useState<Set<number>>(new Set());
  const { toast } = useToast();

  const generatePoints = async () => {
    setAnalyzing(true);
    setError(null);
    
    try {
      const response = await prescopingService.analyze(auditType, department, auditId);
      
      if (response.data?.success) {
        setDiscussionPoints(response.data.discussionPoints || []);
        setRiskPredictions(response.data.riskPrediction || []);
        setRecommendedScope(response.data.recommendedScope || '');
        toast({
          title: 'Analysis complete',
          description: `Generated ${response.data.discussionPoints?.length || 0} discussion points`,
        });
      } else {
        setError(response.data?.error || 'Analysis failed');
      }
    } catch (err) {
      setError('Failed to generate discussion points');
    } finally {
      setAnalyzing(false);
    }
  };

  const toggleItem = (index: number) => {
    const newOpen = new Set(openItems);
    if (newOpen.has(index)) {
      newOpen.delete(index);
    } else {
      newOpen.add(index);
    }
    setOpenItems(newOpen);
  };

  const severityColors: Record<string, string> = {
    high: 'bg-red-100 text-red-800 border-red-200',
    medium: 'bg-yellow-100 text-yellow-800 border-yellow-200',
    low: 'bg-green-100 text-green-800 border-green-200',
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Lightbulb className="w-5 h-5" />
          Smart Discussion Points
        </CardTitle>
        <CardDescription>
          AI-generated topics for your pre-scoping meeting
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {/* Generate Button */}
        <Button 
          onClick={generatePoints} 
          disabled={analyzing}
          className="w-full"
        >
          {analyzing ? (
            <Loader2 className="w-4 h-4 mr-2 animate-spin" />
          ) : (
            <RefreshCw className="w-4 h-4 mr-2" />
          )}
          {analyzing ? 'Analyzing...' : 'Generate Discussion Points'}
        </Button>

        {/* Error */}
        {error && (
          <Alert variant="destructive">
            <AlertCircle className="h-4 w-4" />
            <AlertTitle>Error</AlertTitle>
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}

        {/* Risk Predictions */}
        {riskPredictions.length > 0 && (
          <div className="space-y-2">
            <h4 className="text-sm font-medium flex items-center gap-2">
              <AlertCircle className="w-4 h-4" />
              Predicted High-Risk Areas
            </h4>
            <div className="flex flex-wrap gap-2">
              {riskPredictions.map((risk, index) => (
                <Badge 
                  key={index} 
                  className={severityColors[risk.likelihood] || 'bg-gray-100'}
                >
                  {risk.area}
                </Badge>
              ))}
            </div>
          </div>
        )}

        {/* Discussion Points */}
        {discussionPoints.length > 0 ? (
          <div className="space-y-2">
            <h4 className="text-sm font-medium">Discussion Topics</h4>
            {discussionPoints.map((point, index) => (
              <Collapsible 
                key={index}
                open={openItems.has(index)}
                onOpenChange={() => toggleItem(index)}
              >
                <CollapsibleTrigger asChild>
                  <div className="flex items-center justify-between p-3 bg-muted rounded-md cursor-pointer hover:bg-muted/80">
                    <div className="flex items-center gap-2">
                      <MessageSquare className="w-4 h-4 text-muted-foreground" />
                      <span className="text-sm font-medium">{point.topic}</span>
                    </div>
                    {openItems.has(index) ? (
                      <ChevronUp className="w-4 h-4" />
                    ) : (
                      <ChevronDown className="w-4 h-4" />
                    )}
                  </div>
                </CollapsibleTrigger>
                <CollapsibleContent className="p-3 border rounded-md mt-1 space-y-2">
                  <div>
                    <span className="text-xs font-medium text-muted-foreground">Question:</span>
                    <p className="text-sm">{point.question}</p>
                  </div>
                  <div>
                    <span className="text-xs font-medium text-muted-foreground">Evidence Needed:</span>
                    <p className="text-sm">{point.evidence_needed}</p>
                  </div>
                </CollapsibleContent>
              </Collapsible>
            ))}
          </div>
        ) : !analyzing && !error && (
          <p className="text-sm text-muted-foreground text-center py-4">
            Click "Generate Discussion Points" to analyze your audit and get AI-suggested topics
          </p>
        )}

        {/* Recommended Scope */}
        {recommendedScope && (
          <div className="p-3 bg-blue-50 border border-blue-200 rounded-md">
            <span className="text-xs font-medium text-blue-800">Recommended Scope:</span>
            <p className="text-sm text-blue-700 mt-1">{recommendedScope}</p>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

export default DiscussionPoints;