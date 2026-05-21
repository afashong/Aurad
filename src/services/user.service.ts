/**
 * User Management Service (Super Admin only)
 * Handles user CRUD operations
 */

import { api, ApiResponse } from './api';
import { User } from '../types/auth';

export interface UserListResponse {
  users: User[];
  total: number;
  page: number;
  limit: number;
}

export interface CreateUserRequest {
  username: string;
  email: string;
  password: string;
  firstName: string;
  lastName: string;
  role: 'auditor' | 'audit_head' | 'super_admin';
  department?: string;
  isActive?: boolean;
  avatar?: string;
}

class UserService {
  /**
   * Get all users (Super Admin only)
   */
  async getUsers(params?: {
    role?: string;
    department?: string;
    is_active?: boolean;
    page?: number;
    limit?: number;
  }): Promise<ApiResponse<UserListResponse>> {
    return await api.get<UserListResponse>('/users', params);
  }

  /**
   * Get user by ID
   */
  async getUserById(userId: string): Promise<ApiResponse<User>> {
    return await api.get<User>(`/users/${userId}`);
  }

  /**
   * Create new user
   */
  async createUser(data: CreateUserRequest): Promise<ApiResponse<User>> {
    return await api.post<User>('/users', data);
  }

  /**
   * Update user
   */
  async updateUser(userId: string, data: Partial<CreateUserRequest>): Promise<ApiResponse<User>> {
    return await api.put<User>(`/users/${userId}`, data);
  }

  /**
   * Delete user
   */
  async deleteUser(userId: string): Promise<ApiResponse<{ message: string }>> {
    return await api.delete(`/users/${userId}`);
  }

  /**
   * Deactivate user account
   */
  async deactivateUser(userId: string): Promise<ApiResponse<{ message: string; user: User }>> {
    return await api.post(`/users/${userId}/deactivate`);
  }

  /**
   * Activate user account
   */
  async activateUser(userId: string): Promise<ApiResponse<{ message: string; user: User }>> {
    return await api.post(`/users/${userId}/activate`);
  }

  /**
   * Reset user password
   */
  async resetPassword(userId: string, newPassword: string): Promise<ApiResponse<{ message: string }>> {
    return await api.post(`/users/${userId}/reset-password`, { newPassword });
  }

  /**
   * Get department colleagues for the current user (all roles).
   * Returns active teammates with inferred availability status.
   */
  async getTeam(): Promise<ApiResponse<{ users: (User & { status: string })[] }>> {
    return await api.get<{ users: (User & { status: string })[] }>('/users/team');
  }
}

// Export singleton instance
export const userService = new UserService();
