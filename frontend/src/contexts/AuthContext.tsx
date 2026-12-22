import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  apiClient,
  ApiError,
  getStoredToken,
  onUnauthorized,
  setStoredToken,
} from '../api/client';
import { LoginPayload, RegisterPayload, UserProfile } from '../types/api';
import { useToast } from './ToastContext';

interface AuthContextValue {
  user: UserProfile | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (payload: LoginPayload) => Promise<UserProfile>;
  register: (payload: RegisterPayload) => Promise<{ autoLoggedIn: boolean; user?: UserProfile }>;
  logout: (message?: string) => void;
  refreshUser: () => Promise<UserProfile | null>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const navigate = useNavigate();
  const location = useLocation();
  const { showToast } = useToast();

  const refreshUser = useCallback(async (): Promise<UserProfile | null> => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setIsLoading(false);
      return null;
    }

    try {
      const profile = await apiClient.getMe();
      if (!profile.is_active) {
        setStoredToken(null);
        setUser(null);
        showToast(
          'Tài khoản của bạn hiện đang tạm khóa. Vui lòng liên hệ Quản trị viên học vụ.',
          'error'
        );
        return null;
      }
      setUser(profile);
      return profile;
    } catch (err) {
      if (err instanceof ApiError && (err.status === 401 || err.status === 403)) {
        setStoredToken(null);
        setUser(null);
      }
      return null;
    } finally {
      setIsLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    void refreshUser();
  }, [refreshUser]);

  useEffect(() => {
    const unsubscribe = onUnauthorized(() => {
      setUser(null);
      const currentPath = `${location.pathname}${location.search}`;
      showToast('Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.', 'warning');
      if (location.pathname !== '/login' && location.pathname !== '/register') {
        navigate(`/login?redirect=${encodeURIComponent(currentPath)}`, { replace: true });
      }
    });
    return unsubscribe;
  }, [location.pathname, location.search, navigate, showToast]);

  const login = useCallback(async (payload: LoginPayload): Promise<UserProfile> => {
    const res = await apiClient.login(payload);
    setStoredToken(res.access_token);
    const profile = res.user ?? (await apiClient.getMe());
    setUser(profile);
    return profile;
  }, []);

  const register = useCallback(
    async (
      payload: RegisterPayload
    ): Promise<{ autoLoggedIn: boolean; user?: UserProfile }> => {
      const res = await apiClient.register(payload);
      if (res?.access_token) {
        setStoredToken(res.access_token);
        const profile = res.user ?? (await apiClient.getMe());
        setUser(profile);
        return { autoLoggedIn: true, user: profile };
      }
      return { autoLoggedIn: false, user: res?.user };
    },
    []
  );

  const logout = useCallback(
    (message?: string) => {
      setStoredToken(null);
      setUser(null);
      if (message) {
        showToast(message, 'info');
      }
      navigate('/login', { replace: true });
    },
    [navigate, showToast]
  );

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: Boolean(user),
        isLoading,
        login,
        register,
        logout,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth phải được sử dụng bên trong AuthProvider.');
  }
  return ctx;
}
