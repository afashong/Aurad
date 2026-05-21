/**
 * AI Service for AURA
 * Integrates with RAG-powered backend for intelligent chat and document Q&A
 */
import { getAccessToken, setAccessToken } from './api';

export interface ChatMessage {
  role: 'user' | 'assistant' | 'system';
  content: string;
}

export interface AuditContext {
  code?: string;
  name?: string;
  type?: string;
  department?: string;
  status?: string;
  phase?: string;
  risk?: string;
}

export interface ChatContext {
  currentAudit?: AuditContext;
  selectedDocuments?: string[];
  userRole?: string;
  taskType?: string;
}

export interface ChatResponse {
  response: string;
  sources: Array<{
    id: string;
    similarity: number;
    metadata: Record<string, any>;
    collection?: string;
  }>;
  type: string;
}

export interface QueryResponse {
  answer: string;
  sources: Array<{
    id: string;
    similarity: number;
    metadata: Record<string, any>;
    collection?: string;
  }>;
  context_used: string[];
  collections_searched?: string[];
  query_type?: string;
}

export interface IngestResult {
  success: boolean;
  document_id?: string;
  chunks_created: number;
  collection: string;
}

export type SearchResultType = 'document' | 'audit' | 'finding';

export interface SearchResult {
  type: SearchResultType;
  id: string;
  title: string;
  similarity: number | null;
  // document
  excerpt?: string;
  collection?: string;
  metadata?: Record<string, any>;
  // audit
  code?: string;
  status?: string;
  riskLevel?: string;
  // finding
  auditId?: string;
  severity?: string;
}

export interface SearchResponse {
  query: string;
  results: SearchResult[];
  total: number;
}

export interface AgentStatus {
  id: string;
  name: string;
  description: string;
  status: 'active' | 'processing' | 'idle' | 'queued';
  activity: string;
  progress?: number;
}

class AIService {
  // Use VITE_BACKEND_URL (no /api suffix) or fall back to port 5000
  private baseUrl: string;
  private token: string | null = null;

  constructor() {
    this.baseUrl = import.meta.env.VITE_BACKEND_URL || window.location.origin;
    this.token = getAccessToken();
  }

  private getHeaders(): HeadersInit {
    const headers: HeadersInit = { 'Content-Type': 'application/json' };
    if (this.token) {
      headers['Authorization'] = `Bearer ${this.token}`;
    }
    return headers;
  }

  /**
   * Refresh token from in-memory store before making a request.
   * Call this on every request so the singleton picks up tokens set after construction.
   */
  private refreshToken() {
    this.token = getAccessToken();
  }

  /**
   * Stream chat response with real-time tokens.
   */
  async chatStream(
    message: string,
    history: ChatMessage[],
    context: ChatContext,
    onToken: (token: string) => void,
    onComplete: (sources?: any[]) => void,
    onError: (error: string) => void
  ): Promise<void> {
    this.refreshToken();
    try {
      const response = await fetch(`${this.baseUrl}/api/v1/chat/`, {
        method: 'POST',
        headers: this.getHeaders(),
        body: JSON.stringify({
          message,
          history: history.map(m => ({ role: m.role, content: m.content })),
          context: {
            currentAudit: context.currentAudit,
            selectedDocuments: context.selectedDocuments,
            userRole: context.userRole,
            taskType: context.taskType,
          },
          stream: true,
          use_rag: true,
          n_results: 5,
        }),
      });

      if (!response.ok) {
        throw new Error(`Chat request failed: ${response.statusText}`);
      }

      const reader = response.body?.getReader();
      const decoder = new TextDecoder();

      if (!reader) throw new Error('No response body available');

      let sources: any[] = [];

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        const chunk = decoder.decode(value);
        const lines = chunk.split('\n');

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const data = JSON.parse(line.slice(6));

              if (data.error) {
                onError(data.error);
                return;
              }

              if (data.token) {
                onToken(data.token);
              }

              if (data.done) {
                if (data.sources) sources = data.sources;
                onComplete(sources);
                return;
              }
            } catch {
              // skip malformed SSE line
            }
          }
        }
      }

      onComplete(sources);
    } catch (error) {
      onError(error instanceof Error ? error.message : 'Unknown error');
    }
  }

  /**
   * Non-streaming chat for simple queries.
   */
  async chat(
    message: string,
    history: ChatMessage[],
    context: ChatContext
  ): Promise<ChatResponse> {
    this.refreshToken();
    const response = await fetch(`${this.baseUrl}/api/v1/chat/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({
        message,
        history: history.map(m => ({ role: m.role, content: m.content })),
        context: {
          currentAudit: context.currentAudit,
          selectedDocuments: context.selectedDocuments,
          userRole: context.userRole,
          taskType: context.taskType,
        },
        stream: false,
        use_rag: true,
        n_results: 5,
      }),
    });

    if (!response.ok) throw new Error(`Chat request failed: ${response.statusText}`);
    return response.json();
  }

  /**
   * Single-turn RAG query.
   */
  async query(
    query: string,
    context?: ChatContext,
    options?: { n_results?: number; similarity_threshold?: number; task_type?: string }
  ): Promise<QueryResponse> {
    this.refreshToken();
    const response = await fetch(`${this.baseUrl}/api/v1/chat/query`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({
        query,
        context: context
          ? { currentAudit: context.currentAudit, userRole: context.userRole }
          : undefined,
        n_results: options?.n_results || 5,
        similarity_threshold: options?.similarity_threshold || 0.7,
        task_type: options?.task_type,
      }),
    });

    if (!response.ok) throw new Error(`Query request failed: ${response.statusText}`);
    return response.json();
  }

  /**
   * Ingest a document into the RAG system (JSON text content).
   */
  async ingestDocument(
    content: string,
    metadata: Record<string, any>,
    collection: string = 'audit_documents'
  ): Promise<IngestResult> {
    this.refreshToken();
    const response = await fetch(`${this.baseUrl}/api/v1/chat/ingest`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ content, metadata, collection }),
    });

    if (!response.ok) throw new Error(`Document ingestion failed: ${response.statusText}`);
    return response.json();
  }

  /**
   * Upload a file directly to the RAG ingestion endpoint.
   * Uses the versioned URL to bypass the catch-all redirect — multipart
   * boundaries are not preserved through 308 redirects in all browsers.
   */
  async uploadDocument(
    file: File,
    collection: string = 'audit_policies',
  ): Promise<{ docId: string; filename: string; collection: string; charsIndexed: number; message: string }> {
    this.refreshToken();
    const formData = new FormData();
    formData.append('file', file);
    formData.append('collection', collection);

    const headers: HeadersInit = this.token ? { Authorization: `Bearer ${this.token}` } : {};
    const response = await fetch(`${this.baseUrl}/api/v1/chat/upload`, {
      method: 'POST',
      headers,
      credentials: 'include',
      body: formData,
    });

    if (!response.ok) {
      const err = await response.json().catch(() => ({ error: response.statusText }));
      throw new Error(err.error || response.statusText);
    }
    return response.json();
  }

  /**
   * List available collections.
   */
  async listCollections() {
    this.refreshToken();
    const response = await fetch(`${this.baseUrl}/api/v1/chat/collections`, {
      headers: this.getHeaders(),
    });
    if (!response.ok) throw new Error(`Failed to list collections: ${response.statusText}`);
    return response.json();
  }

  /**
   * Get collection statistics.
   */
  async getCollectionStats() {
    this.refreshToken();
    const response = await fetch(`${this.baseUrl}/api/v1/chat/stats`, {
      headers: this.getHeaders(),
    });
    if (!response.ok) throw new Error(`Failed to get stats: ${response.statusText}`);
    return response.json();
  }

  /**
   * Fast semantic search — vector retrieval + DB lookup, no LLM.
   * Use for as-you-type search dropdowns.
   */
  async search(
    q: string,
    options?: { n_results?: number; collections?: string[] }
  ): Promise<SearchResponse> {
    this.refreshToken();
    const params = new URLSearchParams({ q });
    if (options?.n_results) params.set('n_results', String(options.n_results));
    if (options?.collections?.length) params.set('collections', options.collections.join(','));

    const response = await fetch(`${this.baseUrl}/api/v1/chat/search?${params}`, {
      headers: this.getHeaders(),
    });
    if (!response.ok) throw new Error(`Search failed: ${response.statusText}`);
    return response.json();
  }

  setToken(token: string) {
    this.token = token;
    setAccessToken(token);
  }

  clearAuth() {
    this.token = null;
    setAccessToken(null);
  }

  private async request<T>(path: string, options?: RequestInit): Promise<T> {
    this.refreshToken();
    const response = await fetch(`${this.baseUrl}/api/v1${path}`, {
      ...options,
      headers: { ...this.getHeaders(), ...options?.headers },
    });
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}: ${response.statusText}`);
    }
    return response.json();
  }

  async getAgentStatuses(): Promise<{ agents: AgentStatus[] }> {
    const res = await this.request<{ agents: AgentStatus[] }>('/system/agents');
    return res;
  }
}

export const aiService = new AIService();
