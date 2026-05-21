import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider } from '../contexts/AuthContext';
import { ThemeProvider } from '../contexts/ThemeContext';
import { SocketProvider } from '../contexts/SocketContext';
import {
  LoginPage, UnauthorizedPage,
  HRAuditsPage, FinanceAuditsPage,
  AuditDetailPage,
  FindingDetailPage,
  UserManagementPage,
  WorkflowVisualizerPage,
  SystemSettingsPage,
  AITrainingPage,
  SkillsAgentsStudio,
} from './pages';
import { DashboardLayout } from './components/dashboard/DashboardLayout';
import { ProtectedRoute } from './components/auth/ProtectedRoute';
import { UserRole } from '../types/auth';

export default function App() {
  return (
    <ThemeProvider>
    <AuthProvider>
      <SocketProvider>
      <BrowserRouter>
        <div className="min-h-screen w-full bg-background relative">
          <Routes>
            {/* Public Routes */}
            <Route path="/login" element={<LoginPage />} />
            <Route path="/unauthorized" element={<UnauthorizedPage />} />

            {/* Protected Dashboard - All authenticated users */}
            <Route
              path="/dashboard"
              element={
                <ProtectedRoute allowedRoles={[UserRole.AUDITOR, UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN]}>
                  <DashboardLayout />
                </ProtectedRoute>
              }
            />

            {/* HR Audits - Audit Head only */}
            <Route
              path="/audits/hr"
              element={
                <ProtectedRoute allowedRoles={[UserRole.AUDIT_HEAD]}>
                  <HRAuditsPage />
                </ProtectedRoute>
              }
            />

            {/* Finance Audits - Audit Head only */}
            <Route
              path="/audits/finance"
              element={
                <ProtectedRoute allowedRoles={[UserRole.AUDIT_HEAD]}>
                  <FinanceAuditsPage />
                </ProtectedRoute>
              }
            />

            {/* Audit detail — all authenticated roles */}
            <Route
              path="/audits/:auditId"
              element={
                <ProtectedRoute allowedRoles={[UserRole.AUDITOR, UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN]}>
                  <AuditDetailPage />
                </ProtectedRoute>
              }
            />

            {/* Finding detail — all authenticated roles */}
            <Route
              path="/findings/:findingId"
              element={
                <ProtectedRoute allowedRoles={[UserRole.AUDITOR, UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN]}>
                  <FindingDetailPage />
                </ProtectedRoute>
              }
            />

            {/* User management — Super Admin only */}
            <Route
              path="/admin/users"
              element={
                <ProtectedRoute allowedRoles={[UserRole.SUPER_ADMIN]}>
                  <UserManagementPage />
                </ProtectedRoute>
              }
            />

            {/* Workflow visualizer — Audit Head + Super Admin */}
            <Route
              path="/workflows"
              element={
                <ProtectedRoute allowedRoles={[UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN]}>
                  <WorkflowVisualizerPage />
                </ProtectedRoute>
              }
            />

            {/* System Settings - Super Admin only */}
            <Route
              path="/settings"
              element={
                <ProtectedRoute allowedRoles={[UserRole.SUPER_ADMIN]}>
                  <SystemSettingsPage />
                </ProtectedRoute>
              }
            />

            {/* AI Training - Super Admin only */}
            <Route
              path="/ai-training"
              element={
                <ProtectedRoute allowedRoles={[UserRole.SUPER_ADMIN]}>
                  <AITrainingPage />
                </ProtectedRoute>
              }
            />

            {/* Skills & Agents Studio - Super Admin only */}
            <Route
              path="/studio"
              element={
                <ProtectedRoute allowedRoles={[UserRole.SUPER_ADMIN]}>
                  <SkillsAgentsStudio />
                </ProtectedRoute>
              }
            />

            {/* Redirect root to dashboard */}
            <Route path="/" element={<Navigate to="/dashboard" replace />} />

            {/* Catch-all - redirect to dashboard */}
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Routes>
        </div>
      </BrowserRouter>
      </SocketProvider>
    </AuthProvider>
    </ThemeProvider>
  );
}