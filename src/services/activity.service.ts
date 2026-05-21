/**
 * Activity Service
 * Fetches audit access log entries for the activity feed.
 */
import { api } from './api';

export interface ActivityEntry {
  id: string;
  userId: string | null;
  username: string | null;
  resourceType: string;
  resourceId: string | null;
  action: string;
  success: boolean;
  details: Record<string, any> | null;
  errorMessage: string | null;
  timestamp: string;
}

export interface ActivityFilters {
  limit?: number;
  resource_type?: string;
  action?: string;
  success?: boolean;
  user_id?: string;
}

export interface ActivityResponse {
  activity: ActivityEntry[];
  total: number;
}

class ActivityService {
  async list(filters: ActivityFilters = {}): Promise<ActivityResponse> {
    const params = new URLSearchParams();
    if (filters.limit) params.set('limit', String(filters.limit));
    if (filters.resource_type) params.set('resource_type', filters.resource_type);
    if (filters.action) params.set('action', filters.action);
    if (filters.success !== undefined) params.set('success', String(filters.success));
    if (filters.user_id) params.set('user_id', filters.user_id);

    const query = params.toString() ? `?${params}` : '';
    const response = await api.get<ActivityResponse>(`/auth/activity${query}`);
    return response.data;
  }
}

export const activityService = new ActivityService();
