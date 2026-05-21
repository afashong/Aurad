import { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { AgentLogsViewer } from '../../components/AgentLogsViewer';
import {
  Brain,
  Upload,
  FileText,
  Database,
  Settings,
  Trash2,
  RefreshCw,
  CheckCircle,
  XCircle,
  Loader2,
  BookOpen,
  Layers,
  HardDrive,
  Cpu,
  Sparkles,
  AlertTriangle,
  Eye,
} from 'lucide-react';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../../components/ui/card';
import { Progress } from '../../components/ui/progress';
import { api } from '../../../services/api';
import { aiService } from '../../../services/ai.service';

const AGENT_COLOR: Record<string, string> = {
  risk_assessor:        '#00A651',
  compliance_auditor:   '#003087',
  document_processor:   '#D4AF37',
  evidence_analyzer:    '#6C757D',
  report_generator:     '#E31E24',
  anomaly_detector:     '#FF6B35',
  orchestrator:         '#8B5CF6',
};

const STATIC_AGENTS = [
  { id: 'risk_assessor',      name: 'Risk Assessor',       desc: 'Analyses findings for risk patterns', status: 'idle' },
  { id: 'compliance_auditor', name: 'Compliance Auditor',  desc: 'Monitors control coverage against frameworks', status: 'idle' },
  { id: 'document_processor', name: 'Document Processor',  desc: 'Categorises and tags new document uploads', status: 'idle' },
  { id: 'evidence_analyzer',  name: 'Evidence Analyzer',   desc: 'Processes evidence files and flags anomalies', status: 'idle' },
  { id: 'report_generator',   name: 'Report Generator',    desc: 'Assists with report drafting and summarisation', status: 'idle' },
];

interface Collection {
  name: string;
  document_count: number;
  status?: string;
  description?: string;
}

interface IngestResult {
  docId: string;
  filename: string;
  collection: string;
  charsIndexed: number;
  message: string;
}

export const AITrainingPage = () => {
  const [activeTab, setActiveTab] = useState('ingest');
  const [collections, setCollections] = useState<Collection[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [selectedCollection, setSelectedCollection] = useState('audit_policies');
  const [ingestResult, setIngestResult] = useState<IngestResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [models, setModels] = useState<any[]>([]);
  const [modelsLoading, setModelsLoading] = useState(true);
  const [agents, setAgents] = useState<any[]>([]);
  const [agentActivities, setAgentActivities] = useState<any[]>([]);
  const [systemHealth, setSystemHealth] = useState<any>(null);
  const [logsAgentId, setLogsAgentId] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const navigate = useNavigate();

  const tabs = [
    { id: 'ingest', label: 'Document Ingestion', icon: Upload },
    { id: 'collections', label: 'Knowledge Base', icon: Database },
    { id: 'models', label: 'AI Models', icon: Cpu },
    { id: 'agents', label: 'AI Agents', icon: Sparkles },
  ];

  useEffect(() => {
    fetchCollections();
    fetchSystemHealth();
  }, []);

  useEffect(() => {
    if (activeTab === 'models') fetchModels();
    if (activeTab === 'agents') fetchAgents();
  }, [activeTab]);

  const fetchCollections = async () => {
    try {
      setLoading(true);
      const result = await aiService.listCollections();
      if (result.collections) {
        setCollections(result.collections);
      }
    } catch (err) {
      console.error('Failed to fetch collections:', err);
    } finally {
      setLoading(false);
    }
  };

  const fetchSystemHealth = async () => {
    try {
      const res = await api.get<any>('/system/health');
      if (res.data) {
        setSystemHealth(res.data);
      }
    } catch (err) {
      console.error('Failed to fetch system health:', err);
    }
  };

  const fetchModels = async () => {
    try {
      setModelsLoading(true);
      const res = await api.get<{ models: any[] }>('/system/infrastructure/ollama');
      if (res.data?.models) {
        setModels(res.data.models);
      }
    } catch (err) {
      console.error('Failed to fetch models:', err);
    } finally {
      setModelsLoading(false);
    }
  };

const fetchAgents = async () => {
    try {
      const result = await aiService.getAgentStatuses();
      if (result.agents) {
        setAgents(result.agents);
      }
      // Also fetch audit logs for agent activity
      const logsRes = await api.get<{ logs: any[] }>('/system/audit-logs', { limit: 20 });
      if (logsRes.data?.logs) {
        setAgentActivities(logsRes.data.logs);
      }
    } catch (err: any) {
      console.error('Failed to fetch agents:', err);
    }
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      if (file.size > 50 * 1024 * 1024) {
        setError('File size must be less than 50MB');
        return;
      }
      setSelectedFile(file);
      setError(null);
      setIngestResult(null);
    }
  };

  const handleUpload = async () => {
    if (!selectedFile) return;

    setUploading(true);
    setUploadProgress(0);
    setError(null);
    setIngestResult(null);

    try {
      const progressInterval = setInterval(() => {
        setUploadProgress(prev => Math.min(prev + 10, 90));
      }, 200);

      const result = await aiService.uploadDocument(selectedFile, selectedCollection);

      clearInterval(progressInterval);
      setUploadProgress(100);
      setIngestResult(result);
      fetchCollections();
    } catch (err: any) {
      setError(err.message || 'Upload failed');
    } finally {
      setUploading(false);
    }
  };

  const handleDeleteCollection = async (collectionName: string) => {
    if (!confirm(`Delete collection "${collectionName}"? This will remove all indexed documents.`)) return;

    try {
      await api.delete(`/chat/collection?collection=${collectionName}`);
      fetchCollections();
    } catch (err: any) {
      setError(err.message || 'Failed to delete collection');
    }
  };

  const handleRefreshCollection = async (collectionName: string) => {
    try {
      await api.post(`/chat/collection/${collectionName}/refresh`);
      fetchCollections();
    } catch (err: any) {
      setError(err.message || 'Failed to refresh collection');
    }
  };

  const handleLoadModel = async (modelName: string) => {
    try {
      await api.post(`/system/models/${modelName}/load`);
      fetchModels();
    } catch (err: any) {
      setError(err.message || 'Failed to load model');
    }
  };

  const handleConfigureModel = async (model: any) => {
    const config = window.prompt(`Configure ${model.name || model.model}\nTemperature (0-2):`, '0.7');
    if (!config) return;
    try {
      await api.post(`/system/models/${model.name || model.model}/configure`, {
        temperature: parseFloat(config) || 0.7,
      });
      fetchModels();
    } catch (err: any) {
      setError(err.message || 'Failed to configure model');
    }
  };

  return (
    <>
    <div className="min-h-screen bg-gradient-to-br from-gray-50 to-gray-100 p-6">
      {/* Header */}
      <div className="mb-8">
        <div className="flex items-center gap-3 mb-2">
          <div className="w-12 h-12 rounded-xl bg-[#003087]/10 flex items-center justify-center">
            <Brain className="w-6 h-6 text-[#003087]" />
          </div>
          <div>
            <h1 className="text-3xl font-bold text-[#003087]">AI Training & Knowledge Base</h1>
            <p className="text-sm text-muted-foreground">Manage AI knowledge, models, and agents</p>
          </div>
        </div>
        <div className="flex items-center gap-2 mt-4">
          <Badge className="bg-[#003087]">Super Admin</Badge>
          <Badge variant="outline" className="border-[#003087] text-[#003087]">
            {systemHealth?.vectordb?.collections || '—'} Collections
          </Badge>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-2 mb-6 border-b border-gray-200">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`flex items-center gap-2 px-4 py-3 border-b-2 transition-all ${
              activeTab === tab.id
                ? 'border-[#003087] text-[#003087] font-semibold'
                : 'border-transparent text-muted-foreground hover:text-[#003087]'
            }`}
          >
            <tab.icon className="w-4 h-4" />
            {tab.label}
          </button>
        ))}
      </div>

      {/* Document Ingestion Tab */}
      {activeTab === 'ingest' && (
        <div className="grid grid-cols-3 gap-6">
          {/* Upload Card */}
          <div className="col-span-2">
            <Card>
              <CardHeader>
                <CardTitle>Upload Documents for AI Training</CardTitle>
                <CardDescription>
                  Upload policies, procedures, regulations, and audit documents to train the AI. Supported formats: PDF, DOCX, TXT
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                {/* Collection Selector */}
                <div>
                  <label className="block text-sm font-medium mb-2">Target Knowledge Base</label>
                  <select
                    value={selectedCollection}
                    onChange={(e) => setSelectedCollection(e.target.value)}
                    className="w-full px-4 py-2 border border-gray-300 rounded-lg"
                  >
                    <option value="audit_policies">Audit Policies</option>
                    <option value="audit_procedures">Audit Procedures</option>
                    <option value="past_audits">Past Audits</option>
                    <option value="evidence_library">Evidence Library</option>
                    <option value="control_frameworks">Control Frameworks</option>
                    <option value="regulations">Regulations</option>
                  </select>
                </div>

                {/* File Drop Zone */}
                <div
                  className={`border-2 border-dashed rounded-lg p-8 text-center transition-colors ${
                    selectedFile
                      ? 'border-[#003087] bg-[#003087]/5'
                      : 'border-gray-300 hover:border-[#003087] cursor-pointer'
                  }`}
                  onClick={() => fileInputRef.current?.click()}
                >
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept=".pdf,.docx,.doc,.txt,.md"
                    onChange={handleFileSelect}
                    className="hidden"
                  />
                  {selectedFile ? (
                    <div className="flex items-center justify-center gap-3">
                      <FileText className="w-8 h-8 text-[#003087]" />
                      <div className="text-left">
                        <p className="font-medium">{selectedFile.name}</p>
                        <p className="text-sm text-muted-foreground">
                          {(selectedFile.size / 1024 / 1024).toFixed(2)} MB
                        </p>
                      </div>
                    </div>
                  ) : (
                    <>
                      <Upload className="w-12 h-12 text-gray-400 mx-auto mb-4" />
                      <p className="font-medium mb-1">Drop files here or click to browse</p>
                      <p className="text-sm text-muted-foreground">PDF, DOCX, TXT (Max 50MB)</p>
                    </>
                  )}
                </div>

                {/* Upload Progress */}
                {uploading && (
                  <div className="space-y-2">
                    <div className="flex justify-between text-sm">
                      <span>Uploading and indexing...</span>
                      <span>{uploadProgress}%</span>
                    </div>
                    <Progress value={uploadProgress} className="h-2" />
                  </div>
                )}

                {/* Upload Button */}
                <Button
                  onClick={handleUpload}
                  disabled={!selectedFile || uploading}
                  className="w-full bg-[#003087] hover:bg-[#003087]/90"
                >
                  {uploading ? (
                    <>
                      <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                      Processing...
                    </>
                  ) : (
                    <>
                      <Upload className="w-4 h-4 mr-2" />
                      Upload & Index
                    </>
                  )}
                </Button>

                {/* Error Message */}
                {error && (
                  <div className="flex items-center gap-2 p-3 bg-red-50 border border-red-200 rounded-lg text-red-700">
                    <XCircle className="w-4 h-4" />
                    <span className="text-sm">{error}</span>
                  </div>
                )}

                {/* Success Message */}
                {ingestResult && (
                  <div className="flex items-center gap-2 p-3 bg-green-50 border border-green-200 rounded-lg text-green-700">
                    <CheckCircle className="w-4 h-4" />
                    <span className="text-sm">
                      {ingestResult.message} — {ingestResult.charsIndexed.toLocaleString()} characters indexed into <strong>{ingestResult.collection}</strong>.
                    </span>
                  </div>
                )}
              </CardContent>
            </Card>

            {/* Quick Actions */}
            <Card className="mt-6">
              <CardHeader>
                <CardTitle>Quick Actions</CardTitle>
              </CardHeader>
              <CardContent className="grid grid-cols-2 gap-4">
                <Button variant="outline" onClick={fetchCollections}>
                  <RefreshCw className="w-4 h-4 mr-2" />
                  Refresh Index
                </Button>
                <Button variant="outline" onClick={() => setActiveTab('collections')}>
                  <Eye className="w-4 h-4 mr-2" />
                  Preview Index Stats
                </Button>
              </CardContent>
            </Card>
          </div>

          {/* Info Card */}
          <div className="space-y-6">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <BookOpen className="w-5 h-5" />
                  How It Works
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4 text-sm">
                <div className="flex gap-3">
                  <div className="w-6 h-6 rounded-full bg-[#003087] text-white flex items-center justify-center text-xs font-bold flex-shrink-0">1</div>
                  <p>Upload your documents (policies, procedures, regulations)</p>
                </div>
                <div className="flex gap-3">
                  <div className="w-6 h-6 rounded-full bg-[#003087] text-white flex items-center justify-center text-xs font-bold flex-shrink-0">2</div>
                  <p>Documents are chunked and converted to embeddings</p>
                </div>
                <div className="flex gap-3">
                  <div className="w-6 h-6 rounded-full bg-[#003087] text-white flex items-center justify-center text-xs font-bold flex-shrink-0">3</div>
                  <p>Embeddings are stored in the vector database</p>
                </div>
                <div className="flex gap-3">
                  <div className="w-6 h-6 rounded-full bg-[#003087] text-white flex items-center justify-center text-xs font-bold flex-shrink-0">4</div>
                  <p>AI uses this knowledge to answer your questions</p>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Layers className="w-5 h-5" />
                  Supported Documents
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-2">
                {['Policies & Procedures', 'Regulations & Standards', 'Audit Programs', 'Prior Audit Reports', 'Compliance Documents', 'Training Materials'].map((doc) => (
                  <div key={doc} className="flex items-center gap-2 text-sm">
                    <CheckCircle className="w-4 h-4 text-green-500" />
                    <span>{doc}</span>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>
        </div>
      )}

      {/* Collections Tab */}
      {activeTab === 'collections' && (
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-semibold">Indexed Knowledge Bases</h2>
            <Button variant="outline" onClick={fetchCollections}>
              <RefreshCw className="w-4 h-4 mr-2" />
              Refresh
            </Button>
          </div>

          {loading ? (
            <div className="flex items-center justify-center py-12">
              <Loader2 className="w-8 h-8 animate-spin text-[#003087]" />
            </div>
          ) : collections.length === 0 ? (
            <Card>
              <CardContent className="py-12 text-center">
                <Database className="w-12 h-12 text-gray-300 mx-auto mb-4" />
                <p className="text-muted-foreground">No knowledge bases found</p>
                <p className="text-sm text-muted-foreground">Upload documents to create a knowledge base</p>
              </CardContent>
            </Card>
          ) : (
            <div className="grid grid-cols-2 gap-4">
              {collections.map((collection) => (
                <Card key={collection.name}>
                  <CardHeader className="pb-2">
                    <div className="flex items-center justify-between">
                      <CardTitle className="text-lg">{collection.name}</CardTitle>
                      <Badge variant="outline">{collection.document_count || 0} documents</Badge>
                    </div>
                    <CardDescription>
                      {collection.description || `Collection: ${collection.name}`}
                    </CardDescription>
                  </CardHeader>
                  <CardContent>
                    <div className="flex items-center gap-4 text-sm text-muted-foreground mb-4">
                      <div className="flex items-center gap-1">
                        <HardDrive className="w-4 h-4" />
                        <span>{collection.vectors_count || collection.points_count || 0} vectors</span>
                      </div>
                      <div className="flex items-center gap-1">
                        <CheckCircle className="w-4 h-4 text-green-500" />
                        <span>Active</span>
                      </div>
                    </div>
                    <div className="flex gap-2">
                      <Button size="sm" variant="outline" onClick={() => handleRefreshCollection(collection.name)}>
                        <Eye className="w-4 h-4 mr-1" />
                        View
                      </Button>
                      <Button size="sm" variant="outline" onClick={() => handleRefreshCollection(collection.name)}>
                        <RefreshCw className="w-4 h-4 mr-1" />
                        Refresh
                      </Button>
                      <Button size="sm" variant="outline" className="text-red-500 hover:text-red-600" onClick={() => handleDeleteCollection(collection.name)}>
                        <Trash2 className="w-4 h-4" />
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Models Tab */}
      {activeTab === 'models' && (
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-semibold">AI Models Configuration</h2>
            <Button variant="outline" onClick={fetchModels}>
              <RefreshCw className="w-4 h-4 mr-2" />
              Refresh
            </Button>
          </div>

          {modelsLoading ? (
            <div className="flex items-center justify-center py-12">
              <Loader2 className="w-8 h-8 animate-spin text-[#003087]" />
            </div>
          ) : models.length === 0 ? (
            <Card>
              <CardContent className="py-12 text-center">
                <Cpu className="w-12 h-12 text-gray-300 mx-auto mb-4" />
                <p className="text-muted-foreground">No models found</p>
                <p className="text-sm text-muted-foreground">Ensure Ollama is running and has models installed</p>
              </CardContent>
            </Card>
          ) : (
            <div className="grid grid-cols-2 gap-4">
              {models.map((model, idx) => (
                <Card key={idx}>
                  <CardHeader className="pb-2">
                    <div className="flex items-center justify-between">
                      <CardTitle className="text-lg">{model.name || model.model}</CardTitle>
                      <Badge className={model.status === 'loaded' ? 'bg-green-500' : 'bg-gray-400'}>
                        {model.status === 'loaded' ? 'Active' : 'Available'}
                      </Badge>
                    </div>
                  </CardHeader>
                  <CardContent>
                    <div className="space-y-2 text-sm mb-4">
                      {model.size && (
                        <div className="flex justify-between">
                          <span className="text-muted-foreground">Size:</span>
                          <span>{Math.round(model.size / 1_000_000)} MB</span>
                        </div>
                      )}
                      {model.details?.parameter_size && (
                        <div className="flex justify-between">
                          <span className="text-muted-foreground">Parameters:</span>
                          <span>{model.details.parameter_size}</span>
                        </div>
                      )}
                      {model.details?.quantization_level && (
                        <div className="flex justify-between">
                          <span className="text-muted-foreground">Quantization:</span>
                          <span>{model.details.quantization_level}</span>
                        </div>
                      )}
                    </div>
                    <div className="flex gap-2">
                      <Button 
                        size="sm" 
                        className="bg-[#003087]"
                        onClick={() => handleLoadModel(model.name || model.model)}
                        disabled={model.status === 'loaded'}
                      >
                        {model.status === 'loaded' ? 'Loaded' : 'Load'}
                      </Button>
                      <Button size="sm" variant="outline" onClick={() => handleConfigureModel(model)}>
                        <Settings className="w-4 h-4 mr-1" />
                        Configure
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}

          {/* Model Tiers Info */}
          <Card>
            <CardHeader>
              <CardTitle>Model Tiers</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-3 gap-4">
                <div className="p-4 border rounded-lg">
                  <h4 className="font-medium mb-2">Tier 1: Fast</h4>
                  <p className="text-sm text-muted-foreground">Lightweight models for quick queries</p>
                  <Badge className="mt-2 bg-green-100 text-green-700">7B parameters</Badge>
                </div>
                <div className="p-4 border rounded-lg">
                  <h4 className="font-medium mb-2">Tier 2: Balanced</h4>
                  <p className="text-sm text-muted-foreground">Good balance of speed and quality</p>
                  <Badge className="mt-2 bg-blue-100 text-blue-700">14B parameters</Badge>
                </div>
                <div className="p-4 border rounded-lg">
                  <h4 className="font-medium mb-2">Tier 3: Complex</h4>
                  <p className="text-sm text-muted-foreground">Best quality for complex tasks</p>
                  <Badge className="mt-2 bg-purple-100 text-purple-700">32B parameters</Badge>
                </div>
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {/* Agents Tab */}
      {activeTab === 'agents' && (
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-semibold">AI Agents Configuration</h2>
            <Button variant="outline" onClick={fetchAgents}>
              <RefreshCw className="w-4 h-4 mr-2" />
              Refresh
            </Button>
          </div>

          <div className="grid grid-cols-2 gap-4">
            {(agents.length > 0 ? agents : STATIC_AGENTS).map((agent) => {
              const color = AGENT_COLOR[agent.id] ?? '#6C757D';
              const isActive = agent.status === 'active' || agent.status === 'processing';
              return (
                <Card key={agent.id}>
                  <CardContent className="p-6">
                    <div className="flex items-start justify-between mb-4">
                      <div className="flex items-center gap-3">
                        <div
                          className="w-10 h-10 rounded-lg flex items-center justify-center"
                          style={{ backgroundColor: `${color}20` }}
                        >
                          <Brain className="w-5 h-5" style={{ color }} />
                        </div>
                        <div>
                          <h4 className="font-semibold">{agent.name}</h4>
                          <p className="text-sm text-muted-foreground">{agent.description ?? agent.desc ?? ''}</p>
                        </div>
                      </div>
                      <Badge className={isActive ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-600'}>
                        {isActive ? 'Active' : (agent.status ?? 'Idle')}
                      </Badge>
                    </div>
                    {agent.progress != null && (
                      <Progress value={agent.progress} className="h-1 mb-3" />
                    )}
                    <div className="flex gap-2">
                      <Button size="sm" variant="outline" onClick={() => navigate('/studio')}>
                        <Settings className="w-4 h-4 mr-1" />
                        Configure
                      </Button>
                      <Button size="sm" variant="outline" onClick={() => setLogsAgentId(agent.id)}>
                        View Logs
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              );
            })}
          </div>

          {/* Agent Activity */}
          <Card>
            <CardHeader>
              <CardTitle>Agent Activity</CardTitle>
              <CardDescription>Recent agent task execution history</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-3">
                {agentActivities.length === 0 && (
                  <p className="text-sm text-muted-foreground text-center py-4">No recent activity</p>
                )}
                {agentActivities.map((activity: any, idx: number) => (
                  <div key={idx} className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
                    <div className="flex items-center gap-3">
                      {activity.success ? (
                        <CheckCircle className="w-4 h-4 text-green-500" />
                      ) : (
                        <XCircle className="w-4 h-4 text-red-500" />
                      )}
                      <div>
                        <p className="text-sm font-medium">{activity.resource_type || 'System'}</p>
                        <p className="text-xs text-muted-foreground">{activity.action || 'action'}</p>
                      </div>
                    </div>
                    <span className="text-xs text-muted-foreground">
                      {activity.created_at ? new Date(activity.created_at).toLocaleTimeString() : '—'}
                    </span>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>

    {logsAgentId && (
      <AgentLogsViewer agentId={logsAgentId} onClose={() => setLogsAgentId(null)} />
    )}
    </>
  );
};
