/**
 * Authentication Service
 * Handles login, logout, token management, and user profile
 */

import { api, ApiResponse, setAccessToken, getAccessToken } from './api';
import { User, OnboardingData } from '../types/auth';

export interface LoginRequest {
  username: string;
  password: string;
}

export interface LoginResponse {
  token?: string;
  user?: User;
  requires_2fa?: boolean;
  message?: string;
}

export interface SendOtpResponse {
  message: string;
}

export interface OnboardingResponse {
  message: string;
  user: User;
  aratSync?: {
    status: string;
    message: string;
  };
}

class AuthService {
  /**
   * Login with username and password
   */
  async login(username: string, password: string, totpCode?: string): Promise<ApiResponse<LoginResponse>> {
    const response = await api.post<LoginResponse>('/auth/login', {
      username,
      password,
      ...(totpCode ? { totp_code: totpCode } : {}),
    });

    if (response.data?.token && response.data?.user) {
      // Access token stored in-memory only — never touches localStorage/sessionStorage.
      setAccessToken(response.data.token);
      // User profile is kept exclusively in AuthContext React state.
      // sessionStorage is XSS-readable, so we do not persist the user object there.
    }

    return response;
  }

  async sendLoginOtp(email: string): Promise<ApiResponse<SendOtpResponse>> {
    return await api.post<SendOtpResponse>('/auth/send-otp', { email });
  }

  async verifyLoginOtp(email: string, code: string): Promise<ApiResponse<LoginResponse>> {
    const response = await api.post<LoginResponse>('/auth/verify-login-otp', { email, code });

    if (response.data?.token && response.data?.user) {
      setAccessToken(response.data.token);
    }

    return response;
  }

  /**
   * Passwordless login using only an authenticator (TOTP) code.
   */
  async totpLogin(username: string, code: string): Promise<ApiResponse<LoginResponse>> {
    const response = await api.post<LoginResponse>('/auth/totp-login', { username, code });

    if (response.data?.token && response.data?.user) {
      setAccessToken(response.data.token);
    }

    return response;
  }

  /**
   * Rehydrate access token from the HttpOnly refresh cookie.
   * Call this once on page load before rendering protected routes.
   * Returns the new access token on success, or an error response if the
   * cookie is absent or expired.
   */
  async refresh(): Promise<ApiResponse<{ token: string }>> {
    const response = await api.post<{ token: string }>('/auth/refresh');
    if (response.data?.token) {
      setAccessToken(response.data.token);
    }
    return response;
  }

  /**
   * Logout current user
   */
  async logout(): Promise<ApiResponse<void>> {
    const response = await api.post('/auth/logout');
    setAccessToken(null);
    return response;
  }

  /**
   * Verify token validity
   */
  async verifyToken(): Promise<ApiResponse<{ valid: boolean; user: User }>> {
    return await api.get('/auth/verify');
  }

  /**
   * Get current user profile
   */
  async getCurrentUser(): Promise<ApiResponse<User>> {
    return await api.get('/auth/me');
  }

  /**
   * Update current user profile
   */
  async updateProfile(data: {
    firstName?: string;
    lastName?: string;
    avatar?: string;
  }): Promise<ApiResponse<User>> {
    return await api.put('/auth/me', data);
  }

  /**
   * Change current user's password
   */
  async changePassword(currentPassword: string, newPassword: string): Promise<ApiResponse<{ message: string }>> {
    return await api.post('/auth/change-password', {
      current_password: currentPassword,
      new_password: newPassword,
    });
  }

  /**
   * Complete user onboarding
   */
  async completeOnboarding(data: OnboardingData): Promise<ApiResponse<OnboardingResponse>> {
    const response = await api.post<OnboardingResponse>('/auth/onboarding', data);

    return response;
  }

  /**
   * Get the in-memory access token.
   * Returns null if the user is not authenticated or after a page reload
   * before refresh() has been called.
   */
  getStoredToken(): string | null {
    return getAccessToken();
  }

  /**
   * Check if user is authenticated (in-memory token is present).
   * Returns false after a page reload until refresh() rehydrates the token.
   */
  isAuthenticated(): boolean {
    return !!getAccessToken();
  }

  /**
   * Fetch the current user's permissions from the backend.
   * Returns a resource → actions map that is authoritative over any
   * hardcoded frontend constant.
   */
  async getPermissions(): Promise<ApiResponse<{ permissions: Record<string, string[]> }>> {
    return await api.get<{ permissions: Record<string, string[]> }>('/auth/permissions');
  }

  /**
   * Clear authentication data
   */
  clearAuth(): void {
    setAccessToken(null);
  }
}

// Export singleton instance
export const authService = new AuthService();
