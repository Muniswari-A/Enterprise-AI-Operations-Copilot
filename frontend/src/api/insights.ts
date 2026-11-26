import { apiClient } from './client';
import { OperationalInsightsResponse } from '../types';

export const insightsApi = {
  getOperationalInsights: async (): Promise<OperationalInsightsResponse> => {
    const res = await apiClient.get<OperationalInsightsResponse>('/ai/insights');
    return res.data;
  },
};
