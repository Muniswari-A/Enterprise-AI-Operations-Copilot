import { apiClient } from './client';
import { EmailDraftGenerateRequest, EmailDraftGenerateResponse } from '../types';

export const drafterApi = {
  generateEmailDraft: async (
    payload: EmailDraftGenerateRequest
  ): Promise<EmailDraftGenerateResponse> => {
    const res = await apiClient.post<EmailDraftGenerateResponse>('/ai/email-draft', payload);
    return res.data;
  },
};
