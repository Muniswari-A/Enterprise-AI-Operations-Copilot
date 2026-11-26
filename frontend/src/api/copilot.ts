import { apiClient } from './client';
import { PolicyCitation } from '../types';

export interface ChatMessage {
  role: 'user' | 'assistant' | 'system';
  content: string;
  timestamp?: string;
}

export interface ToolExecutionResult {
  tool: string;
  title: string;
  data: Record<string, any>;
}

export interface CopilotChatResponse {
  message: string;
  tools_executed: ToolExecutionResult[];
  citations: PolicyCitation[];
  model: string;
  provider: string;
  is_mock: boolean;
  session_id?: string;
}

export interface AIHealthStatus {
  status: string;
  provider: string;
  model: string;
  is_mock: boolean;
  details: string;
  latency_ms?: number;
  available_models?: string[];
}

export const copilotApi = {
  chat: async (messages: ChatMessage[], sessionId?: string): Promise<CopilotChatResponse> => {
    const response = await apiClient.post<CopilotChatResponse>('/ai/copilot/chat', {
      messages,
      session_id: sessionId,
    });
    return response.data;
  },

  clearSession: async (sessionId?: string): Promise<{ status: string; message: string }> => {
    const response = await apiClient.post<{ status: string; message: string }>('/ai/copilot/clear', {
      session_id: sessionId,
    });
    return response.data;
  },

  getHealth: async (): Promise<AIHealthStatus> => {
    const response = await apiClient.get<AIHealthStatus>('/ai/health');
    return response.data;
  },
};

export default copilotApi;
