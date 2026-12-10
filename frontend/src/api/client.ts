import axios, { AxiosError, InternalAxiosRequestConfig } from 'axios';
import { TokenResponse } from '../types';

// Resolve base API URL cleanly without duplicate slashes or duplicate /api/v1:
// 1. If VITE_API_URL is configured (e.g. "https://api.onrender.com"), strip accidental quotes,
//    trailing slashes, and an optional trailing "/api/v1" before appending "/api/v1".
// 2. If VITE_API_URL is omitted or empty (local dev), fallback to '/api/v1' to leverage the Vite proxy seamlessly.
const rawApiUrl = (import.meta.env.VITE_API_URL || '').trim().replace(/^["']+|["']+$/g, '').trim();
const normalizedHost = rawApiUrl.replace(/\/+$/, '').replace(/\/api\/v1$/i, '');
export const API_BASE_URL = normalizedHost ? `${normalizedHost}/api/v1` : '/api/v1';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Storage token helpers
export const getAccessToken = (): string | null => localStorage.getItem('copilot_access_token');
export const getRefreshToken = (): string | null => localStorage.getItem('copilot_refresh_token');

export const setTokens = (tokens: TokenResponse): void => {
  localStorage.setItem('copilot_access_token', tokens.access_token);
  localStorage.setItem('copilot_refresh_token', tokens.refresh_token);
};

export const clearTokens = (): void => {
  localStorage.removeItem('copilot_access_token');
  localStorage.removeItem('copilot_refresh_token');
};

// Concurrency queue for 401 refresh handling
let isRefreshing = false;
let failedQueue: Array<{
  resolve: (value?: unknown) => void;
  reject: (reason?: unknown) => void;
}> = [];

const processQueue = (error: Error | null) => {
  failedQueue.forEach((promise) => {
    if (error) {
      promise.reject(error);
    } else {
      promise.resolve();
    }
  });
  failedQueue = [];
};

// Request Interceptor: Attach Bearer Token
apiClient.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    const token = getAccessToken();
    if (token && config.headers) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Response Interceptor: Handle 401 & Rotating Refresh Token
apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as InternalAxiosRequestConfig & { _retry?: boolean };

    // Avoid infinite loop if refresh endpoint itself failed with 401 or request already retried
    if (error.response?.status === 401 && originalRequest && !originalRequest._retry) {
      if (originalRequest.url?.includes('/auth/login') || originalRequest.url?.includes('/auth/refresh')) {
        return Promise.reject(error);
      }

      const refreshToken = getRefreshToken();
      if (!refreshToken) {
        clearTokens();
        window.dispatchEvent(new Event('auth:session-expired'));
        return Promise.reject(error);
      }

      if (isRefreshing) {
        // Queue concurrent requests while refreshing
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        })
          .then(() => {
            const token = getAccessToken();
            if (token && originalRequest.headers) {
              originalRequest.headers.Authorization = `Bearer ${token}`;
            }
            return apiClient(originalRequest);
          })
          .catch((err) => Promise.reject(err));
      }

      originalRequest._retry = true;
      isRefreshing = true;

      try {
        // Direct axios call without interceptor recursion
        const refreshResponse = await axios.post<TokenResponse>(
          `${API_BASE_URL}/auth/refresh`,
          { refresh_token: refreshToken },
          { headers: { 'Content-Type': 'application/json' } }
        );

        const newTokens = refreshResponse.data;
        setTokens(newTokens);

        // Update default and current request headers
        if (originalRequest.headers) {
          originalRequest.headers.Authorization = `Bearer ${newTokens.access_token}`;
        }

        processQueue(null);
        return apiClient(originalRequest);
      } catch (refreshErr) {
        processQueue(refreshErr as Error);
        clearTokens();
        window.dispatchEvent(new Event('auth:session-expired'));
        return Promise.reject(refreshErr);
      } finally {
        isRefreshing = false;
      }
    }

    return Promise.reject(error);
  }
);

export const formatApiError = (error: unknown): string => {
  if (axios.isAxiosError(error)) {
    if (!error.response) {
      return `Network Error: Unable to reach the backend API (${API_BASE_URL}). Verify VITE_API_URL, Render backend status, and backend CORS ALLOWED_ORIGINS.`;
    }
    const detail = error.response?.data?.detail;
    if (typeof detail === 'string') {
      return detail;
    }
    if (Array.isArray(detail) && detail.length > 0) {
      return detail.map((d: { msg?: string }) => d.msg || 'Invalid field').join(', ');
    }
    if (error.message) {
      return error.message;
    }
  }
  return 'An unexpected error occurred. Please try again.';
};
