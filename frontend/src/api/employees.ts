import { apiClient } from './client';
import {
  Employee,
  EmployeeCreate,
  EmployeeUpdate,
  EmployeeStatusUpdate,
  EmployeePagination,
  UnlinkedUser,
} from '../types';

export interface EmployeeListParams {
  skip?: number;
  limit?: number;
  search?: string;
  department_id?: number;
  employment_status?: string;
  designation?: string;
}

export const employeeApi = {
  listEmployees: async (params?: EmployeeListParams): Promise<EmployeePagination> => {
    const response = await apiClient.get<EmployeePagination>('/employees/', { params });
    return response.data;
  },

  getMyProfile: async (): Promise<Employee> => {
    const response = await apiClient.get<Employee>('/employees/me');
    return response.data;
  },

  getEmployeeById: async (id: number): Promise<Employee> => {
    const response = await apiClient.get<Employee>(`/employees/${id}`);
    return response.data;
  },

  getUnlinkedUsers: async (): Promise<UnlinkedUser[]> => {
    const response = await apiClient.get<UnlinkedUser[]>('/employees/unlinked-users');
    return response.data;
  },

  createEmployee: async (data: EmployeeCreate): Promise<Employee> => {
    const response = await apiClient.post<Employee>('/employees/', data);
    return response.data;
  },

  updateEmployee: async (id: number, data: EmployeeUpdate): Promise<Employee> => {
    const response = await apiClient.put<Employee>(`/employees/${id}`, data);
    return response.data;
  },

  updateEmployeeStatus: async (
    id: number,
    data: EmployeeStatusUpdate
  ): Promise<Employee> => {
    const response = await apiClient.patch<Employee>(`/employees/${id}/status`, data);
    return response.data;
  },
};
