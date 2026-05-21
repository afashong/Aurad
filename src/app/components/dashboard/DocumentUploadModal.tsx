import { useState } from 'react';
import { Upload, X, FileText, AlertCircle, CheckCircle2 } from 'lucide-react';
import { Button } from '../ui/button';
import { Badge } from '../ui/badge';

interface DocumentUploadModalProps {
  isOpen: boolean;
  onClose: () => void;
  onUpload: (file: File, category: string, workflow: string) => void;
}

// Document categories based on audit requirements
const DOCUMENT_CATEGORIES = [
  { value: 'financial_statements', label: 'Financial Statements', description: 'Balance sheets, income statements, cash flow' },
  { value: 'policies', label: 'Policies & Procedures', description: 'Internal policies, SOPs, guidelines' },
  { value: 'evidence', label: 'Evidence & Supporting Docs', description: 'Transaction records, approvals, correspondence' },
  { value: 'workpapers', label: 'Audit Workpapers', description: 'Testing documents, analysis sheets' },
  { value: 'reports', label: 'Reports', description: 'Previous audit reports, management reports' },
  { value: 'compliance', label: 'Compliance Documents', description: 'Regulatory filings, certifications' },
  { value: 'other', label: 'Other Documents', description: 'Miscellaneous documents' },
];

// Available workflows for document processing
const WORKFLOWS = [
  { value: 'financial_analysis', label: 'Financial Analysis', description: 'Extract and analyze financial data' },
  { value: 'compliance_check', label: 'Compliance Check', description: 'Verify regulatory compliance' },
  { value: 'risk_assessment', label: 'Risk Assessment', description: 'Identify and assess risks' },
  { value: 'evidence_extraction', label: 'Evidence Extraction', description: 'Extract audit evidence' },
  { value: 'document_classification', label: 'Document Classification', description: 'Auto-classify and organize' },
  { value: 'custom', label: 'Custom Workflow', description: 'Use custom workflow configuration' },
];

export function DocumentUploadModal({ isOpen, onClose, onUpload }: DocumentUploadModalProps) {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [selectedCategory, setSelectedCategory] = useState<string>('');
  const [selectedWorkflow, setSelectedWorkflow] = useState<string>('');
  const [isDragging, setIsDragging] = useState(false);
  const [step, setStep] = useState<'upload' | 'category' | 'workflow' | 'confirm'>(selectedFile ? 'category' : 'upload');

  if (!isOpen) return null;

  const handleFileSelect = (file: File) => {
    setSelectedFile(file);
    setStep('category');
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files[0];
    if (file) {
      handleFileSelect(file);
    }
  };

  const handleFileInput = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      handleFileSelect(file);
    }
  };

  const handleCategorySelect = (category: string) => {
    setSelectedCategory(category);
    setStep('workflow');
  };

  const handleWorkflowSelect = (workflow: string) => {
    setSelectedWorkflow(workflow);
    setStep('confirm');
  };

  const handleConfirmUpload = () => {
    if (selectedFile && selectedCategory && selectedWorkflow) {
      onUpload(selectedFile, selectedCategory, selectedWorkflow);
      handleClose();
    }
  };

  const handleClose = () => {
    setSelectedFile(null);
    setSelectedCategory('');
    setSelectedWorkflow('');
    setStep('upload');
    onClose();
  };

  const formatFileSize = (bytes: number) => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
  };

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
      <div className="bg-white rounded-lg shadow-2xl max-w-2xl w-full max-h-[90vh] overflow-y-auto">
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b border-gray-200">
          <div>
            <h2 className="text-2xl font-semibold text-[#003087]">Upload Document</h2>
            <p className="text-sm text-muted-foreground mt-1">
              {step === 'upload' && 'Select a document to upload'}
              {step === 'category' && 'Choose document category'}
              {step === 'workflow' && 'Select processing workflow'}
              {step === 'confirm' && 'Confirm and upload'}
            </p>
          </div>
          <button
            onClick={handleClose}
            className="text-muted-foreground hover:text-foreground transition-colors"
          >
            <X className="w-6 h-6" />
          </button>
        </div>

        {/* Progress Indicator */}
        <div className="px-6 pt-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <div className={`w-8 h-8 rounded-full flex items-center justify-center ${
                step === 'upload' ? 'bg-[#003087] text-white' : 'bg-[#00A651] text-white'
              }`}>
                {step === 'upload' ? '1' : <CheckCircle2 className="w-5 h-5" />}
              </div>
              <span className="text-sm font-medium">File</span>
            </div>
            <div className="flex-1 h-1 bg-gray-200 mx-2">
              <div className={`h-full bg-[#00A651] transition-all ${
                ['category', 'workflow', 'confirm'].includes(step) ? 'w-full' : 'w-0'
              }`} />
            </div>
            <div className="flex items-center gap-2">
              <div className={`w-8 h-8 rounded-full flex items-center justify-center ${
                step === 'category' ? 'bg-[#003087] text-white' :
                ['workflow', 'confirm'].includes(step) ? 'bg-[#00A651] text-white' :
                'bg-gray-200 text-gray-400'
              }`}>
                {['workflow', 'confirm'].includes(step) ? <CheckCircle2 className="w-5 h-5" /> : '2'}
              </div>
              <span className="text-sm font-medium">Category</span>
            </div>
            <div className="flex-1 h-1 bg-gray-200 mx-2">
              <div className={`h-full bg-[#00A651] transition-all ${
                ['workflow', 'confirm'].includes(step) ? 'w-full' : 'w-0'
              }`} />
            </div>
            <div className="flex items-center gap-2">
              <div className={`w-8 h-8 rounded-full flex items-center justify-center ${
                step === 'workflow' ? 'bg-[#003087] text-white' :
                step === 'confirm' ? 'bg-[#00A651] text-white' :
                'bg-gray-200 text-gray-400'
              }`}>
                {step === 'confirm' ? <CheckCircle2 className="w-5 h-5" /> : '3'}
              </div>
              <span className="text-sm font-medium">Workflow</span>
            </div>
          </div>
        </div>

        {/* Content */}
        <div className="p-6">
          {/* Step 1: File Upload */}
          {step === 'upload' && (
            <div
              onDragOver={(e) => { e.preventDefault(); setIsDragging(true); }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={handleDrop}
              className={`border-2 border-dashed rounded-lg p-12 text-center transition-colors ${
                isDragging ? 'border-[#003087] bg-[#003087]/5' : 'border-gray-300'
              }`}
            >
              <Upload className="w-16 h-16 mx-auto mb-4 text-[#003087]" />
              <h3 className="text-lg font-semibold text-foreground mb-2">
                Drop your document here
              </h3>
              <p className="text-sm text-muted-foreground mb-4">
                or click to browse
              </p>
              <input
                type="file"
                id="file-upload"
                className="hidden"
                onChange={handleFileInput}
                accept=".pdf,.doc,.docx,.xls,.xlsx,.txt"
              />
              <label htmlFor="file-upload">
                <Button className="bg-[#003087] hover:bg-[#003087]/90" type="button" onClick={() => document.getElementById('file-upload')?.click()}>
                  Select File
                </Button>
              </label>
              <p className="text-xs text-muted-foreground mt-4">
                Supported formats: PDF, DOC, DOCX, XLS, XLSX, TXT (Max 50MB)
              </p>
            </div>
          )}

          {/* Step 2: Category Selection */}
          {step === 'category' && selectedFile && (
            <div className="space-y-4">
              <div className="p-4 bg-gray-50 rounded-lg flex items-center gap-3">
                <FileText className="w-10 h-10 text-[#003087]" />
                <div className="flex-1">
                  <p className="font-medium text-foreground">{selectedFile.name}</p>
                  <p className="text-sm text-muted-foreground">{formatFileSize(selectedFile.size)}</p>
                </div>
              </div>

              <div>
                <h3 className="font-semibold text-foreground mb-3">Select Document Category</h3>
                <div className="grid grid-cols-1 gap-3">
                  {DOCUMENT_CATEGORIES.map((category) => (
                    <button
                      key={category.value}
                      onClick={() => handleCategorySelect(category.value)}
                      className="p-4 border border-gray-200 rounded-lg text-left hover:border-[#003087] hover:bg-[#003087]/5 transition-all group"
                    >
                      <div className="flex items-start justify-between">
                        <div>
                          <p className="font-medium text-foreground group-hover:text-[#003087]">
                            {category.label}
                          </p>
                          <p className="text-sm text-muted-foreground mt-1">
                            {category.description}
                          </p>
                        </div>
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* Step 3: Workflow Selection */}
          {step === 'workflow' && selectedFile && (
            <div className="space-y-4">
              <div className="p-4 bg-gray-50 rounded-lg">
                <div className="flex items-center gap-3 mb-2">
                  <FileText className="w-6 h-6 text-[#003087]" />
                  <p className="font-medium text-foreground">{selectedFile.name}</p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant="outline" className="text-xs">
                    {DOCUMENT_CATEGORIES.find(c => c.value === selectedCategory)?.label}
                  </Badge>
                  <span className="text-xs text-muted-foreground">{formatFileSize(selectedFile.size)}</span>
                </div>
              </div>

              <div>
                <h3 className="font-semibold text-foreground mb-3">Select Processing Workflow</h3>
                <div className="grid grid-cols-1 gap-3">
                  {WORKFLOWS.map((workflow) => (
                    <button
                      key={workflow.value}
                      onClick={() => handleWorkflowSelect(workflow.value)}
                      className="p-4 border border-gray-200 rounded-lg text-left hover:border-[#003087] hover:bg-[#003087]/5 transition-all group"
                    >
                      <div className="flex items-start justify-between">
                        <div>
                          <p className="font-medium text-foreground group-hover:text-[#003087]">
                            {workflow.label}
                          </p>
                          <p className="text-sm text-muted-foreground mt-1">
                            {workflow.description}
                          </p>
                        </div>
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* Step 4: Confirmation */}
          {step === 'confirm' && selectedFile && (
            <div className="space-y-6">
              <div className="p-6 bg-gradient-to-r from-[#003087]/5 to-[#00A651]/5 rounded-lg border border-[#003087]/20">
                <div className="flex items-start gap-4">
                  <CheckCircle2 className="w-8 h-8 text-[#00A651] flex-shrink-0 mt-1" />
                  <div className="flex-1">
                    <h3 className="font-semibold text-foreground mb-3">Ready to Upload</h3>
                    <div className="space-y-2">
                      <div className="flex items-center justify-between">
                        <span className="text-sm text-muted-foreground">File:</span>
                        <span className="text-sm font-medium text-foreground">{selectedFile.name}</span>
                      </div>
                      <div className="flex items-center justify-between">
                        <span className="text-sm text-muted-foreground">Size:</span>
                        <span className="text-sm font-medium text-foreground">{formatFileSize(selectedFile.size)}</span>
                      </div>
                      <div className="flex items-center justify-between">
                        <span className="text-sm text-muted-foreground">Category:</span>
                        <Badge variant="outline" className="text-xs">
                          {DOCUMENT_CATEGORIES.find(c => c.value === selectedCategory)?.label}
                        </Badge>
                      </div>
                      <div className="flex items-center justify-between">
                        <span className="text-sm text-muted-foreground">Workflow:</span>
                        <Badge className="bg-[#003087] text-xs">
                          {WORKFLOWS.find(w => w.value === selectedWorkflow)?.label}
                        </Badge>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              <div className="p-4 bg-blue-50 border border-blue-200 rounded-lg flex items-start gap-3">
                <AlertCircle className="w-5 h-5 text-blue-600 flex-shrink-0 mt-0.5" />
                <div>
                  <p className="text-sm font-medium text-blue-900">What happens next?</p>
                  <p className="text-xs text-blue-700 mt-1">
                    Your document will be automatically processed using the selected workflow.
                    AI agents will analyze, classify, and extract relevant information.
                    You'll receive a notification when processing is complete.
                  </p>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between p-6 border-t border-gray-200">
          <Button
            variant="outline"
            onClick={step === 'upload' ? handleClose : () => {
              if (step === 'category') setStep('upload');
              else if (step === 'workflow') setStep('category');
              else if (step === 'confirm') setStep('workflow');
            }}
          >
            {step === 'upload' ? 'Cancel' : 'Back'}
          </Button>

          {step === 'confirm' && (
            <Button
              className="bg-[#00A651] hover:bg-[#00A651]/90"
              onClick={handleConfirmUpload}
            >
              Upload & Process
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}
