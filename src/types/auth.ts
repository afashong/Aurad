export enum UserRole {
  AUDITOR = 'auditor',
  AUDIT_HEAD = 'audit_head',
  SUPER_ADMIN = 'super_admin'
}

export interface User {
  id: string;
  username?: string;
  email: string;
  firstName?: string;
  lastName?: string;
  role: UserRole;
  department?: string;
  isActive?: boolean;
  avatar?: string;
  hasCompletedOnboarding?: boolean;
  totpEnabled?: boolean;
  onboardingData?: OnboardingData;
  status?: string;
  name?: string;
  lastLogin?: string;
  auditsCompleted?: number;
}

export interface OnboardingData {
  employeeId?: string;
  department?: string;
  experience?: string;
  bio?: string;
  certifications?: string[];
  skills?: string[];
  remoteDays?: string[];
  availability?: {[key: string]: string};
  preferences?: any;
}

export interface AuthContextType {
  user: User | null;
  role: UserRole | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (username: string, password: string, totpCode?: string) => Promise<{ requires_2fa?: boolean }>;
  sendLoginOtp: (email: string) => Promise<void>;
  verifyLoginOtp: (email: string, code: string) => Promise<void>;
  loginWithTotp: (username: string, code: string) => Promise<void>;
  logout: () => Promise<void>;
  hasPermission: (resource: string, action: string) => boolean;
  hasRole: (allowedRoles: UserRole[]) => boolean;
  completeOnboarding: (data: OnboardingData) => Promise<void>;
}

export interface LoginCredentials {
  username: string;
  password: string;
}

export interface AuthResponse {
  token: string;
  user: User;
}

export interface PermissionCheck {
  resource: string;
  action: string;
  allowedRoles: UserRole[];
}

// Component visibility by role
export const COMPONENT_VISIBILITY: Record<string, UserRole[]> = {
  PendingApprovals: [UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN],
  HRFinanceAuditTabs: [UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN],
  TeamAnalytics: [UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN],
  InfrastructureHealth: [UserRole.SUPER_ADMIN],
  UserManagement: [UserRole.SUPER_ADMIN],
  SystemConfig: [UserRole.SUPER_ADMIN],
  ModelManagement: [UserRole.SUPER_ADMIN],
  AuditTrail: [UserRole.SUPER_ADMIN],
  MyAuditsOnly: [UserRole.AUDITOR],
  AssignAuditButton: [UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN],
  ApprovalActions: [UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN],
};

// Route permissions
export const ROUTE_PERMISSIONS: Record<string, UserRole[]> = {
  '/dashboard': [UserRole.AUDITOR, UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN],
  '/workflows': [UserRole.AUDITOR, UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN],
  '/agents': [UserRole.AUDITOR, UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN],
  '/documents': [UserRole.AUDITOR, UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN],
  '/reports': [UserRole.AUDITOR, UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN],
  '/audits/hr': [UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN],
  '/audits/finance': [UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN],
  '/approvals': [UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN],
  '/analytics': [UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN],
  '/settings': [UserRole.SUPER_ADMIN],
  '/users': [UserRole.SUPER_ADMIN],
  '/system': [UserRole.SUPER_ADMIN],
  '/infrastructure': [UserRole.SUPER_ADMIN],
};
