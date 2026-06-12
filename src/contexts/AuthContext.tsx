import { createContext, useContext, useState, useEffect, ReactNode } from 'react';
import { User, UserRole, AuthContextType, OnboardingData } from '../types/auth';
import { authService } from '../services';

const AuthContext = createContext<AuthContextType | undefined>(undefined);

interface AuthProviderProps {
  children: ReactNode;
}

export const AuthProvider = ({ children }: AuthProviderProps) => {
  const [user, setUser] = useState<User | null>(null);
  const [permissions, setPermissions] = useState<Record<string, string[]>>({});
  const [isLoading, setIsLoading] = useState(true);

  /**
   * Load permissions from the backend for the current user.
   * Called after every successful login and token rehydration.
   * Silently fails — missing permissions default to empty (deny all).
   */
  const loadPermissions = async () => {
    try {
      const response = await authService.getPermissions();
      if (response.data?.permissions) {
        setPermissions(response.data.permissions);
      }
    } catch {
      setPermissions({});
    }
  };

  // Rehydrate auth state from the HttpOnly refresh cookie on every page load.
  // The access token is in-memory only (not persisted), so the refresh cookie
  // is the sole durable credential. If the cookie is absent or expired the
  // user simply stays logged out — no localStorage to clear.
  useEffect(() => {
    const initializeAuth = async () => {
      try {
        // Exchange the refresh cookie for a new in-memory access token.
        const refreshResponse = await authService.refresh();
        if (!refreshResponse.data?.token) {
          // No valid refresh cookie — user is not authenticated.
          return;
        }

        // Access token is now in-memory. Verify it and fetch the user record.
        const verifyResponse = await authService.verifyToken();
        if (verifyResponse.data?.valid && verifyResponse.data?.user) {
          setUser(verifyResponse.data.user);
          await loadPermissions();
        }
      } catch (error) {
        console.error('Auth initialization error:', error);
        // Refresh or verify failed — remain logged out.
      } finally {
        setIsLoading(false);
      }
    };

    initializeAuth();
  }, []);

  /**
   * Login user with username and password.
   * Returns { requires_2fa: true } if TOTP code is needed, or resolves on success.
   */
  const login = async (
    username: string,
    password: string,
    totpCode?: string
  ): Promise<{ requires_2fa?: boolean }> => {
    const response = await authService.login(username, password, totpCode);

    if (response.error) {
      throw new Error(response.error);
    }

    if (response.data?.requires_2fa) {
      return { requires_2fa: true };
    }

    if (response.data?.user) {
      setUser(response.data.user);
      await loadPermissions();
    }

    return {};
  };

  const sendLoginOtp = async (email: string): Promise<void> => {
    const response = await authService.sendLoginOtp(email);
    if (response.error) {
      throw new Error(response.error);
    }
  };

  const verifyLoginOtp = async (email: string, code: string): Promise<void> => {
    const response = await authService.verifyLoginOtp(email, code);
    if (response.error) {
      throw new Error(response.error);
    }
    if (response.data?.user) {
      setUser(response.data.user);
      await loadPermissions();
    }
  };

  /**
   * Passwordless login using only an authenticator (TOTP) code.
   */
  const loginWithTotp = async (username: string, code: string): Promise<void> => {
    const response = await authService.totpLogin(username, code);
    if (response.error) {
      throw new Error(response.error);
    }
    if (response.data?.user) {
      setUser(response.data.user);
      await loadPermissions();
    }
  };

  /**
   * Logout user — clears in-memory token, sessionStorage user cache, and the
   * HttpOnly refresh cookie (revoked server-side by POST /auth/logout).
   */
  const logout = async (): Promise<void> => {
    await authService.logout();
    setUser(null);
    setPermissions({});
  };

  /**
   * Check if user has permission for a specific resource and action.
   * Uses permissions fetched from the backend on login — not a hardcoded
   * frontend constant — so admin changes to the permission matrix are
   * reflected after the next login without a frontend redeploy.
   */
  const hasPermission = (resource: string, action: string): boolean => {
    if (!user) return false;
    return permissions[resource]?.includes(action) ?? false;
  };

  /**
   * Check if user has one of the allowed roles
   */
  const hasRole = (allowedRoles: UserRole[]): boolean => {
    if (!user) return false;
    return allowedRoles.includes(user.role);
  };

  /**
   * Complete onboarding and save user data
   */
  const completeOnboarding = async (data: OnboardingData): Promise<void> => {
    if (!user) return;

    const response = await authService.completeOnboarding(data);

    if (response.error) {
      throw new Error(response.error);
    }

    if (response.data) {
      setUser(response.data.user);
    }
  };

  const value: AuthContextType = {
    user,
    role: user?.role || null,
    isAuthenticated: !!user,
    isLoading,
    login,
    sendLoginOtp,
    verifyLoginOtp,
    loginWithTotp,
    logout,
    hasPermission,
    hasRole,
    completeOnboarding,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

/**
 * Hook to access auth context
 */
export const useAuth = (): AuthContextType => {
  const context = useContext(AuthContext);

  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }

  return context;
};

export default AuthContext;
