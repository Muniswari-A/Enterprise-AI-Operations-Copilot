import { apiClient } from './client';

export interface AuditLogItem {
  id: number;
  entity_type: string;
  entity_id: number;
  action: string;
  actor_user_id: number | null;
  actor_email: string | null;
  details: string | null;
  created_at: string;
}

export interface AuditLogListResponse {
  total: number;
  items: AuditLogItem[];
  skip: number;
  limit: number;
}

export interface AuditLogFilterParams {
  entity_type?: string;
  action?: string;
  search?: string;
  skip?: number;
  limit?: number;
}

export const auditApi = {
  getAuditLogs: async (params?: AuditLogFilterParams): Promise<AuditLogListResponse> => {
    const response = await apiClient.get<AuditLogListResponse>('/admin/audit-logs', { params });
    return response.data;
  },
};
