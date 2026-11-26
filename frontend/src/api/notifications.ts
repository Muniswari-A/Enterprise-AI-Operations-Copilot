import { apiClient } from './client';

export interface NotificationItem {
  id: number;
  user_id: number;
  title: string;
  message: string;
  category: string;
  priority: string;
  is_read: boolean;
  read_at: string | null;
  reference_type: string | null;
  reference_id: number | null;
  created_at: string;
}

export interface NotificationCountResponse {
  unread_count: number;
}

export interface NotificationFilterParams {
  is_read?: boolean;
  category?: string;
  skip?: number;
  limit?: number;
}

export const notificationApi = {
  listNotifications: async (params?: NotificationFilterParams): Promise<NotificationItem[]> => {
    const response = await apiClient.get<NotificationItem[]>('/notifications', { params });
    return response.data;
  },

  getUnreadCount: async (): Promise<NotificationCountResponse> => {
    const response = await apiClient.get<NotificationCountResponse>('/notifications/unread-count');
    return response.data;
  },

  markAsRead: async (notificationId: number): Promise<NotificationItem> => {
    const response = await apiClient.patch<NotificationItem>(`/notifications/${notificationId}/read`);
    return response.data;
  },

  markAllAsRead: async (): Promise<{ detail: string; marked_count: number }> => {
    const response = await apiClient.post<{ detail: string; marked_count: number }>('/notifications/mark-all-read');
    return response.data;
  },

  broadcastNotification: async (payload: {
    title: string;
    message: string;
    category?: string;
    target_role?: string | null;
  }): Promise<{ message: string; recipients_count: number }> => {
    const response = await apiClient.post<{ message: string; recipients_count: number }>('/notifications/broadcast', payload);
    return response.data;
  },
};
