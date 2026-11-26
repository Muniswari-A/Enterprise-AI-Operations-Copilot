import React, { createContext, useContext, useState, useEffect, useCallback, ReactNode } from 'react';
import { apiClient, setTokens, clearTokens, getAccessToken, formatApiError } from '../api/client';
import { UserMeResponse, TokenResponse } from '../types';

interface AuthContextType {
  user: UserMeResponse | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  error: string | null;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  hasRole: (role: string | string[]) => boolean;
  hasPermission: (permission: string | string[]) => boolean;
  refreshUserProfile: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<UserMeResponse | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const fetchUserProfile = useCallback(async (): Promise<UserMeResponse | null> => {
    try {
      const response = await apiClient.get<UserMeResponse>('/auth/me');
      setUser(response.data);
      return response.data;
    } catch {
      clearTokens();
      setUser(null);
      return null;
    }
  }, []);

  // Restore session on initial mount
  useEffect(() => {
    const initializeAuth = async () => {
      const token = getAccessToken();
      if (token) {
        await fetchUserProfile();
      }
      setIsLoading(false);
    };

    initializeAuth();

    // Listen for 401 session expired broadcast from Axios interceptor
    const handleSessionExpired = () => {
      setUser(null);
      setError('Session expired. Please log in again.');
    };

    window.addEventListener('auth:session-expired', handleSessionExpired);
    return () => {
      window.removeEventListener('auth:session-expired', handleSessionExpired);
    };
  }, [fetchUserProfile]);

  const login = async (email: string, password: string): Promise<void> => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await apiClient.post<TokenResponse>('/auth/login', { email, password });
      setTokens(response.data);
      await fetchUserProfile();
    } catch (err) {
      const message = formatApiError(err);
      setError(message);
      throw new Error(message);
    } finally {
      setIsLoading(false);
    }
  };

  const logout = async (): Promise<void> => {
    const refreshToken = localStorage.getItem('copilot_refresh_token');
    try {
      if (refreshToken) {
        await apiClient.post('/auth/logout', { refresh_token: refreshToken });
      }
    } catch {
      // Ignore network errors on logout
    } finally {
      clearTokens();
      setUser(null);
      setError(null);
    }
  };

  const hasRole = (role: string | string[]): boolean => {
    if (!user || !user.roles) return false;
    // SUPER_ADMIN has full role access
    if (user.roles.includes('SUPER_ADMIN')) return true;
    const requiredRoles = Array.isArray(role) ? role : [role];
    return requiredRoles.some((r) => user.roles.includes(r));
  };

  const hasPermission = (permission: string | string[]): boolean => {
    if (!user || !user.permissions) return false;
    // SUPER_ADMIN has all permissions
    if (user.roles && user.roles.includes('SUPER_ADMIN')) return true;
    const requiredPerms = Array.isArray(permission) ? permission : [permission];
    return requiredPerms.some((p) => user.permissions.includes(p));
  };

  const refreshUserProfile = async (): Promise<void> => {
    await fetchUserProfile();
  };

  const value: AuthContextType = {
    user,
    isAuthenticated: !!user,
    isLoading,
    error,
    login,
    logout,
    hasRole,
    hasPermission,
    refreshUserProfile,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export const useAuth = (): AuthContextType => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
