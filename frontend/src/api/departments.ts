import { apiClient } from './client';
import {
  Department,
  DepartmentCreate,
  DepartmentUpdate,
  DepartmentStatusUpdate,
  Employee,
} from '../types';

export interface DepartmentListParams {
  skip?: number;
  limit?: number;
  is_active?: boolean;
}

export const departmentApi = {
  listDepartments: async (params?: DepartmentListParams): Promise<Department[]> => {
    const response = await apiClient.get<Department[]>('/departments/', { params });
    return response.data;
  },

  getDepartmentById: async (id: number): Promise<Department> => {
    const response = await apiClient.get<Department>(`/departments/${id}`);
    return response.data;
  },

  createDepartment: async (data: DepartmentCreate): Promise<Department> => {
    const response = await apiClient.post<Department>('/departments/', data);
    return response.data;
  },

  updateDepartment: async (id: number, data: DepartmentUpdate): Promise<Department> => {
    const response = await apiClient.put<Department>(`/departments/${id}`, data);
    return response.data;
  },

  updateDepartmentStatus: async (
    id: number,
    data: DepartmentStatusUpdate
  ): Promise<Department> => {
    const response = await apiClient.patch<Department>(`/departments/${id}/status`, data);
    return response.data;
  },

  getDepartmentEmployees: async (id: number): Promise<Employee[]> => {
    const response = await apiClient.get<Employee[]>(`/departments/${id}/employees`);
    return response.data;
  },
};
