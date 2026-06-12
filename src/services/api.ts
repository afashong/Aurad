/**
 * Base API Client for AURA Frontend
 * Handles all HTTP requests to backend with authentication
 */

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api';

export interface ApiResponse<T = any> {
  data?: T;
  error?: string;
  message?: string;
}

/**
 * In-memory access token store.
 *
 * The access token is intentionally NOT persisted to localStorage or
 * sessionStorage. Storing JWTs in Web Storage exposes them to any XSS
 * payload on the same origin. Instead:
 *  - The access token lives here (cleared on page reload).
 *  - The refresh token lives in an HttpOnly SameSite=Strict cookie set by
 *    the backend — inaccessible to JavaScript.
 *  - On page load, AuthContext calls /auth/refresh to rehydrate the access
 *    token from the cookie before rendering protected routes.
 */
let _accessToken: string | null = null;

export function setAccessToken(token: string | null): void {
  _accessToken = token;
}

export function getAccessToken(): string | null {
  return _accessToken;
}

function getCookie(name: string): string | null {
  if (typeof document === 'undefined') return null;
  const prefix = `${name}=`;
  const value = document.cookie
    .split(';')
    .map((part) => part.trim())
    .find((part) => part.startsWith(prefix));
  return value ? decodeURIComponent(value.slice(prefix.length)) : null;
}

class ApiClient {
  private baseURL: string;
  private isRefreshing = false;
  private refreshQueue: Array<(token: string | null) => void> = [];

  constructor(baseURL: string) {
    this.baseURL = baseURL;
  }

  private getToken(): string | null {
    return getAccessToken();
  }

  private shouldBypassRefreshOn401(input: RequestInfo): boolean {
    const url = typeof input === 'string' ? input : input.url;
    return [
      '/auth/login',
      '/auth/verify-login-otp',
      '/auth/refresh',
    ].some((endpoint) => url.includes(endpoint));
  }

  private setToken(token: string): void {
    setAccessToken(token);
  }

  private getHeaders(): HeadersInit {
    const headers: HeadersInit = {
      'Content-Type': 'application/json',
    };
    const token = this.getToken();
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }
    const csrfToken = getCookie('aura_csrf');
    if (csrfToken) {
      headers['X-CSRF-Token'] = csrfToken;
    }
    return headers;
  }

  private getUploadHeaders(): HeadersInit {
    const headers: Record<string, string> = {};
    const token = this.getToken();
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }
    const csrfToken = getCookie('aura_csrf');
    if (csrfToken) {
      headers['X-CSRF-Token'] = csrfToken;
    }
    return headers;
  }

  /**
   * Attempt to refresh the access token using the HttpOnly refresh cookie.
   * Returns the new access token on success, or null on failure.
   */
  private async attemptRefresh(): Promise<string | null> {
    try {
      const response = await fetch(`${this.baseURL}/auth/refresh`, {
        method: 'POST',
        credentials: 'include',
        headers: this.getUploadHeaders(),
      });
      if (!response.ok) return null;
      const data = await response.json();
      if (data.token) {
        this.setToken(data.token);
        return data.token;
      }
      return null;
    } catch {
      return null;
    }
  }

  /**
   * Handle a 401 response: try refreshing once, drain the queue, retry or redirect.
   */
  private async handle401(): Promise<string | null> {
    if (this.isRefreshing) {
      return new Promise<string | null>((resolve) => {
        this.refreshQueue.push(resolve);
      });
    }

    this.isRefreshing = true;
    const newToken = await this.attemptRefresh();
    this.isRefreshing = false;

    // Drain queued callers
    this.refreshQueue.forEach((cb) => cb(newToken));
    this.refreshQueue = [];

    if (!newToken) {
      // In-memory token is already null (setToken was never called).
      // Redirect to login — AuthContext will clear user state on mount.
      window.location.href = '/login';
    }

    return newToken;
  }

  /**
   * Handle API response — on 401, attempt token refresh and signal caller to retry.
   */
  private async handleResponse<T>(response: Response): Promise<ApiResponse<T>> {
    const contentType = response.headers.get('content-type');
    const isJson = contentType?.includes('application/json');

    if (!response.ok) {
      if (response.status === 401) {
        // Signal caller to retry after refresh (caller checks for this sentinel)
        throw Object.assign(new Error('401'), { status: 401 });
      }

      const error = isJson ? await response.json() : { error: response.statusText };
      throw new Error(error.error || error.message || 'An error occurred');
    }

    if (isJson) {
      const data = await response.json();
      return { data };
    }

    return { data: null as any };
  }

  /**
   * Execute a fetch, transparently refreshing the token on a single 401.
   */
  private async fetchWithRefresh(
    input: RequestInfo,
    init: RequestInit,
  ): Promise<Response> {
    let response = await fetch(input, init);
    if (response.status !== 401 || this.shouldBypassRefreshOn401(input)) return response;

    const newToken = await this.handle401();
    if (!newToken) {
      // handle401 already redirected; return the original response to stop the chain
      return response;
    }

    // Retry with refreshed token
    const retryInit: RequestInit = {
      ...init,
      headers: {
        ...(init.headers as Record<string, string>),
        Authorization: `Bearer ${newToken}`,
      },
    };
    return fetch(input, retryInit);
  }

  async get<T = any>(endpoint: string, params?: Record<string, any>): Promise<ApiResponse<T>> {
    try {
      const url = new URL(`${this.baseURL}${endpoint}`, window.location.origin);
      if (params) {
        Object.keys(params).forEach((key) => {
          if (params[key] !== undefined && params[key] !== null) {
            url.searchParams.append(key, String(params[key]));
          }
        });
      }
      const response = await this.fetchWithRefresh(url.toString(), {
        method: 'GET',
        headers: this.getHeaders(),
        credentials: 'include',
      });
      return await this.handleResponse<T>(response);
    } catch (error: any) {
      if (error?.status === 401) return { error: 'Session expired' };
      return { error: error instanceof Error ? error.message : 'Request failed' };
    }
  }

  async post<T = any>(endpoint: string, data?: any): Promise<ApiResponse<T>> {
    try {
      const response = await this.fetchWithRefresh(`${this.baseURL}${endpoint}`, {
        method: 'POST',
        headers: this.getHeaders(),
        credentials: 'include',
        body: data ? JSON.stringify(data) : undefined,
      });
      return await this.handleResponse<T>(response);
    } catch (error: any) {
      if (error?.status === 401) return { error: 'Session expired' };
      return { error: error instanceof Error ? error.message : 'Request failed' };
    }
  }

  async put<T = any>(endpoint: string, data?: any): Promise<ApiResponse<T>> {
    try {
      const response = await this.fetchWithRefresh(`${this.baseURL}${endpoint}`, {
        method: 'PUT',
        headers: this.getHeaders(),
        credentials: 'include',
        body: data ? JSON.stringify(data) : undefined,
      });
      return await this.handleResponse<T>(response);
    } catch (error: any) {
      if (error?.status === 401) return { error: 'Session expired' };
      return { error: error instanceof Error ? error.message : 'Request failed' };
    }
  }

  async patch<T = any>(endpoint: string, data?: any): Promise<ApiResponse<T>> {
    try {
      const response = await this.fetchWithRefresh(`${this.baseURL}${endpoint}`, {
        method: 'PATCH',
        headers: this.getHeaders(),
        credentials: 'include',
        body: data ? JSON.stringify(data) : undefined,
      });
      return await this.handleResponse<T>(response);
    } catch (error: any) {
      if (error?.status === 401) return { error: 'Session expired' };
      return { error: error instanceof Error ? error.message : 'Request failed' };
    }
  }

  async delete<T = any>(endpoint: string): Promise<ApiResponse<T>> {
    try {
      const response = await this.fetchWithRefresh(`${this.baseURL}${endpoint}`, {
        method: 'DELETE',
        headers: this.getHeaders(),
        credentials: 'include',
      });
      return await this.handleResponse<T>(response);
    } catch (error: any) {
      if (error?.status === 401) return { error: 'Session expired' };
      return { error: error instanceof Error ? error.message : 'Request failed' };
    }
  }

  async uploadFile<T = any>(endpoint: string, file: File, additionalData?: Record<string, any>): Promise<ApiResponse<T>> {
    try {
      const formData = new FormData();
      formData.append('file', file);
      if (additionalData) {
        Object.keys(additionalData).forEach((key) => {
          formData.append(key, additionalData[key]);
        });
      }
      const response = await this.fetchWithRefresh(`${this.baseURL}${endpoint}`, {
        method: 'POST',
        headers: this.getUploadHeaders(),
        credentials: 'include',
        body: formData,
      });
      return await this.handleResponse<T>(response);
    } catch (error: any) {
      if (error?.status === 401) return { error: 'Session expired' };
      return { error: error instanceof Error ? error.message : 'Upload failed' };
    }
  }

  async uploadFormData<T = any>(endpoint: string, formData: FormData): Promise<ApiResponse<T>> {
    try {
      const response = await this.fetchWithRefresh(`${this.baseURL}${endpoint}`, {
        method: 'POST',
        headers: this.getUploadHeaders(),
        credentials: 'include',
        body: formData,
      });
      return await this.handleResponse<T>(response);
    } catch (error: any) {
      if (error?.status === 401) return { error: 'Session expired' };
      return { error: error instanceof Error ? error.message : 'Upload failed' };
    }
  }
}

// Export singleton instance
export const api = new ApiClient(API_BASE_URL);

// Export API_BASE_URL for direct URL construction if needed
export { API_BASE_URL };
