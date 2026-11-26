import { apiClient } from './client';
import {
  ResignationRequest,
  ResignationSubmitRequest,
  ResignationReviewRequest,
} from '../types';

export const resignationApi = {
  submitResignation: async (payload: ResignationSubmitRequest): Promise<ResignationRequest> => {
    const response = await apiClient.post<ResignationRequest>('/hr/resignations/submit', payload);
    return response.data;
  },

  getMyResignation: async (): Promise<ResignationRequest> => {
    const response = await apiClient.get<ResignationRequest>('/hr/resignations/my-resignation');
    return response.data;
  },

  getEmployeeResignation: async (employeeId: number): Promise<ResignationRequest> => {
    const response = await apiClient.get<ResignationRequest>(`/hr/resignations/employee/${employeeId}`);
    return response.data;
  },

  listResignations: async (params?: {
    status?: string;
    skip?: number;
    limit?: number;
  }): Promise<ResignationRequest[]> => {
    const response = await apiClient.get<ResignationRequest[]>('/hr/resignations', {
      params,
    });
    return response.data;
  },

  reviewResignation: async (
    resignationId: number,
    payload: ResignationReviewRequest
  ): Promise<ResignationRequest> => {
    const response = await apiClient.patch<ResignationRequest>(
      `/hr/resignations/${resignationId}/review`,
      payload
    );
    return response.data;
  },

  withdrawResignation: async (resignationId: number): Promise<ResignationRequest> => {
    const response = await apiClient.patch<ResignationRequest>(
      `/hr/resignations/${resignationId}/review`,
      { status: 'WITHDRAWN' }
    );
    return response.data;
  },
};

export default resignationApi;
