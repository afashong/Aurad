import { api } from './api';
import type { ApiResponse } from './api';

export interface DocPage {
  id: string;
  slug: string;
  title: string;
  summary: string | null;
  category: string;
  content: string;
  isPublished: boolean;
  displayOrder: number;
  createdBy: string | null;
  updatedBy: string | null;
  updatedByName: string | null;
  createdAt: string | null;
  updatedAt: string | null;
}

export interface DocPageListResponse {
  pages: DocPage[];
  total: number;
  page: number;
  limit: number;
}

export interface DocPageResponse {
  page: DocPage;
}

export interface CreateDocPageRequest {
  title: string;
  content: string;
  category?: string;
  summary?: string;
  isPublished?: boolean;
  displayOrder?: number;
  slug?: string;
}

export type UpdateDocPageRequest = Partial<CreateDocPageRequest>;

export interface DocListParams {
  q?: string;
  category?: string;
  include_content?: boolean;
  page?: number;
  limit?: number;
}

export const documentationService = {
  async list(params?: DocListParams): Promise<ApiResponse<DocPageListResponse>> {
    return api.get<DocPageListResponse>('/documentation', {
      include_content: true,
      ...params,
    });
  },

  async get(slug: string): Promise<ApiResponse<DocPageResponse>> {
    return api.get<DocPageResponse>(`/documentation/${slug}`);
  },

  async create(data: CreateDocPageRequest): Promise<ApiResponse<DocPageResponse>> {
    return api.post<DocPageResponse>('/documentation', data);
  },

  async update(slug: string, data: UpdateDocPageRequest): Promise<ApiResponse<DocPageResponse>> {
    return api.patch<DocPageResponse>(`/documentation/${slug}`, data);
  },

  async remove(slug: string): Promise<ApiResponse<{ message: string }>> {
    return api.delete<{ message: string }>(`/documentation/${slug}`);
  },
};
