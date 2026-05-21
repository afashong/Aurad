/**
 * ChecklistManager Component
 * Dynamic checklist generation and management
 */
import { useState, useEffect } from 'react';
import { 
  CheckSquare, Plus, Trash2, RefreshCw, Loader2, 
  ChevronDown, ChevronUp, Send, AlertCircle, CheckCircle
} from 'lucide-react';
import { Button } from '../ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../ui/card';
import { Badge } from '../ui/badge';
import { Checkbox } from '../ui/checkbox';
import { Input } from '../ui/input';
import { Alert, AlertDescription, AlertTitle } from '../ui/alert';
import { 
  Collapsible, 
  CollapsibleContent, 
  CollapsibleTrigger 
} from '../ui/collapsible';
import { prescopingService, type GeneratedChecklist } from '../../../services/prescoping.service';
import { useToast } from '../../../hooks/use-toast';

interface ChecklistManagerProps {
  auditId: string;
  auditType: string;
  onPushToPreRat?: () => void;
}

export function ChecklistManager({ auditId, auditType, onPushToPreRat }: ChecklistManagerProps) {
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [pushing, setPushing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [checklist, setChecklist] = useState<GeneratedChecklist['checklist'] | null>(null);
  const [checkedItems, setCheckedItems] = useState<Set<string>>(new Set());
  const [openSections, setOpenSections] = useState<Set<string>>(new Set());
  const [sendingToPreRat, setSendingToPreRat] = useState(false);
  const { toast } = useToast();

  const generateChecklist = async () => {
    setGenerating(true);
    setError(null);
    
    try {
      const response = await prescopingService.generateChecklist(auditType, auditId);
      
      if (response.data?.success) {
        setChecklist(response.data.checklist);
        toast({
          title: 'Checklist generated',
          description: 'Dynamic checklist created from AI analysis',
        });
      } else {
        setError(response.data?.error || 'Failed to generate checklist');
      }
    } catch (err) {
      setError('Failed to generate checklist');
    } finally {
      setGenerating(false);
    }
  };

  const pushToPreRat = async () => {
    if (!checklist) return;
    
    setSendingToPreRat(true);
    try {
      const response = await prescopingService.pushChecklist(auditId, checklist);
      
      if (response.data?.success) {
        toast({
          title: 'Sent to PreRat',
          description: 'Checklist has been pushed to PreRat',
        });
        onPushToPreRat?.();
      } else {
        const errorMsg = (response.data as any)?.error || 'Failed to push to PreRat';
        toast({
          title: 'Error',
          description: errorMsg,
          variant: 'destructive',
        });
      }
    } catch (err) {
      toast({
        title: 'Error',
        description: 'Failed to push checklist to PreRat',
        variant: 'destructive',
      });
    } finally {
      setSendingToPreRat(false);
    }
  };

  const toggleCheck = (controlId: string) => {
    const newChecked = new Set(checkedItems);
    if (newChecked.has(controlId)) {
      newChecked.delete(controlId);
    } else {
      newChecked.add(controlId);
    }
    setCheckedItems(newChecked);
  };

  const toggleSection = (sectionTitle: string) => {
    const newOpen = new Set(openSections);
    if (newOpen.has(sectionTitle)) {
      newOpen.delete(sectionTitle);
    } else {
      newOpen.add(sectionTitle);
    }
    setOpenSections(newOpen);
  };

  const controlTypeColors: Record<string, string> = {
    preventive: 'bg-blue-100 text-blue-800',
    detective: 'bg-purple-100 text-purple-800',
    corrective: 'bg-orange-100 text-orange-800',
  };

  const progress = checklist 
    ? Math.round((checkedItems.size / 
        (checklist.sections?.reduce((acc, s) => acc + (s.controls?.length || 0), 0) || 1)) * 100)
    : 0;

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <CheckSquare className="w-5 h-5" />
          Dynamic Checklist
        </CardTitle>
        <CardDescription>
          AI-generated checklist based on standards and historical data
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {/* Generate Button */}
        <div className="flex gap-2">
          <Button 
            onClick={generateChecklist} 
            disabled={generating}
            className="flex-1"
          >
            {generating ? (
              <Loader2 className="w-4 h-4 mr-2 animate-spin" />
            ) : (
              <RefreshCw className="w-4 h-4 mr-2" />
            )}
            Generate Checklist
          </Button>
          
          {checklist && (
            <Button 
              onClick={pushToPreRat} 
              disabled={sendingToPreRat}
              variant="outline"
            >
              {sendingToPreRat ? (
                <Loader2 className="w-4 h-4 mr-2 animate-spin" />
              ) : (
                <Send className="w-4 h-4 mr-2" />
              )}
              Push to PreRat
            </Button>
          )}
        </div>

        {/* Progress */}
        {checklist && (
          <div className="space-y-2">
            <div className="flex justify-between text-sm">
              <span>Completion</span>
              <span>{progress}%</span>
            </div>
            <div className="h-2 bg-muted rounded-full overflow-hidden">
              <div 
                className="h-full bg-green-500 transition-all"
                style={{ width: `${progress}%` }}
              />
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

        {/* Checklist */}
        {checklist?.sections ? (
          <div className="space-y-3">
            {checklist.sections.map((section, sIndex) => (
              <Collapsible
                key={sIndex}
                open={openSections.has(section.title)}
                onOpenChange={() => toggleSection(section.title)}
              >
                <CollapsibleTrigger asChild>
                  <div className="flex items-center justify-between p-3 bg-muted rounded-md cursor-pointer hover:bg-muted/80">
                    <div className="flex items-center gap-2">
                      {openSections.has(section.title) ? (
                        <ChevronUp className="w-4 h-4" />
                      ) : (
                        <ChevronDown className="w-4 h-4" />
                      )}
                      <span className="font-medium">{section.title}</span>
                      <Badge variant="outline">
                        {section.controls?.length || 0} controls
                      </Badge>
                    </div>
                  </div>
                </CollapsibleTrigger>
                <CollapsibleContent className="space-y-2 p-3 border rounded-md mt-1">
                  {section.controls?.map((control, cIndex) => (
                    <div 
                      key={cIndex}
                      className="flex items-start gap-3 p-2 rounded hover:bg-muted/50"
                    >
                      <Checkbox
                        id={`${sIndex}-${cIndex}`}
                        checked={checkedItems.has(control.id)}
                        onCheckedChange={() => toggleCheck(control.id)}
                      />
                      <div className="flex-1">
                        <label
                          htmlFor={`${sIndex}-${cIndex}`}
                          className="text-sm font-medium cursor-pointer"
                        >
                          {control.description}
                        </label>
                        <div className="flex gap-2 mt-1">
                          <Badge variant="outline" className="text-xs">
                            {control.reference}
                          </Badge>
                          <Badge className={`text-xs ${controlTypeColors[control.type] || 'bg-gray-100'}`}>
                            {control.type}
                          </Badge>
                        </div>
                      </div>
                    </div>
                  ))}
                </CollapsibleContent>
              </Collapsible>
            ))}
          </div>
        ) : !generating && (
          <p className="text-sm text-muted-foreground text-center py-4">
            Click "Generate Checklist" to create a dynamic checklist based on {auditType} standards
          </p>
        )}
      </CardContent>
    </Card>
  );
}

export default ChecklistManager;