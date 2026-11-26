import { apiClient } from './client';
import {
  LeaveType,
  LeaveBalance,
  LeaveRequest,
  LeaveRequestCreate,
  LeaveRequestAction,
  AttendanceRecord,
} from '../types';

export interface LeaveRequestListParams {
  employee_id?: number;
  status?: string;
  skip?: number;
  limit?: number;
}

export const hrApi = {
  // Leave Balances
  getMyLeaveBalances: async (year?: number): Promise<LeaveBalance[]> => {
    const params = year ? { year } : {};
    const response = await apiClient.get<LeaveBalance[]>('/hr/leave-balances/my-balances', {
      params,
    });
    return response.data;
  },

  getEmployeeLeaveBalances: async (employeeId: number, year?: number): Promise<LeaveBalance[]> => {
    const params = year ? { year } : {};
    const response = await apiClient.get<LeaveBalance[]>(
      `/hr/leave-balances/employee/${employeeId}`,
      { params }
    );
    return response.data;
  },

  // Leave Requests
  getMyLeaveRequests: async (limit: number = 20, skip: number = 0): Promise<LeaveRequest[]> => {
    const response = await apiClient.get<LeaveRequest[]>('/hr/leave-requests', {
      params: { limit, skip },
    });
    return response.data;
  },

  listLeaveRequests: async (params?: LeaveRequestListParams): Promise<LeaveRequest[]> => {
    const response = await apiClient.get<LeaveRequest[]>('/hr/leave-requests', { params });
    return response.data;
  },

  getLeaveRequestById: async (id: number): Promise<LeaveRequest> => {
    const response = await apiClient.get<LeaveRequest>(`/hr/leave-requests/${id}`);
    return response.data;
  },

  applyLeave: async (payload: LeaveRequestCreate): Promise<LeaveRequest> => {
    const response = await apiClient.post<LeaveRequest>('/hr/leave-requests', payload);
    return response.data;
  },

  actionLeaveRequest: async (
    requestId: number,
    action: LeaveRequestAction
  ): Promise<LeaveRequest> => {
    const response = await apiClient.patch<LeaveRequest>(
      `/hr/leave-requests/${requestId}/action`,
      action
    );
    return response.data;
  },

  cancelLeaveRequest: async (requestId: number): Promise<LeaveRequest> => {
    const response = await apiClient.patch<LeaveRequest>(
      `/hr/leave-requests/${requestId}/action`,
      { status: 'CANCELLED' }
    );
    return response.data;
  },

  listLeaveTypes: async (activeOnly: boolean = true): Promise<LeaveType[]> => {
    const response = await apiClient.get<LeaveType[]>('/hr/leave-types', {
      params: { active_only: activeOnly },
    });
    return response.data;
  },

  // Attendance
  getMyAttendance: async (limit: number = 10, skip: number = 0): Promise<AttendanceRecord[]> => {
    const response = await apiClient.get<AttendanceRecord[]>('/hr/attendance', {
      params: { limit, skip },
    });
    return response.data;
  },

  checkInAttendance: async (notes?: string): Promise<AttendanceRecord> => {
    const response = await apiClient.post<AttendanceRecord>('/hr/attendance/check-in', {
      notes: notes || undefined,
    });
    return response.data;
  },

  checkOutAttendance: async (notes?: string): Promise<AttendanceRecord> => {
    const response = await apiClient.post<AttendanceRecord>('/hr/attendance/check-out', {
      notes: notes || undefined,
    });
    return response.data;
  },

  // Resignation
  submitResignation: async (payload: { proposed_last_working_day: string; reason?: string }) => {
    const response = await apiClient.post('/hr/resignations/submit', payload);
    return response.data;
  },

  getMyResignation: async () => {
    const response = await apiClient.get('/hr/resignations/my-resignation');
    return response.data;
  },

  listResignations: async (params?: { status?: string; skip?: number; limit?: number }) => {
    const response = await apiClient.get('/hr/resignations', { params });
    return response.data;
  },

  reviewResignation: async (resignationId: number, payload: any) => {
    const response = await apiClient.patch(`/hr/resignations/${resignationId}/review`, payload);
    return response.data;
  },
};
