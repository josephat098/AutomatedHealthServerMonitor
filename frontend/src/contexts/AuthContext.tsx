import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { User } from '../types';
import { api } from '../services/api';

interface AuthContextType {
  user: User | null;
  token: string | null;
  login: (token: string, user: User, refreshToken?: string) => void;
  logout: () => void;
  hasPermission: (permission: string) => boolean;
  isAuthenticated: boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

function readSavedUser(): User | null {
  try {
    const saved = localStorage.getItem('user');
    return saved ? JSON.parse(saved) : null;
  } catch {
    localStorage.removeItem('user');
    return null;
  }
}

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(readSavedUser);
  const [token, setToken] = useState<string | null>(() => localStorage.getItem('token'));

  const clearSession = useCallback(() => {
    localStorage.removeItem('token');
    localStorage.removeItem('refresh_token');
    localStorage.removeItem('user');
    setToken(null);
    setUser(null);
  }, []);

  useEffect(() => {
    const handleForcedLogout = () => clearSession();
    const handleRefreshed = (event: Event) => {
      const detail = (event as CustomEvent<{ token?: string; user?: User }>).detail;
      if (detail?.token) setToken(detail.token);
      if (detail?.user) setUser(detail.user);
    };
    window.addEventListener('auth:logout', handleForcedLogout);
    window.addEventListener('auth:refreshed', handleRefreshed);
    return () => {
      window.removeEventListener('auth:logout', handleForcedLogout);
      window.removeEventListener('auth:refreshed', handleRefreshed);
    };
  }, [clearSession]);

  useEffect(() => {
    if (!token || user) return;
    let cancelled = false;
    api
      .get<User>('/auth/me')
      .then((res) => {
        if (!cancelled) {
          localStorage.setItem('user', JSON.stringify(res.data));
          setUser(res.data);
        }
      })
      .catch(() => {
        if (!cancelled) clearSession();
      });
    return () => {
      cancelled = true;
    };
  }, [token, user, clearSession]);

  const login = (newToken: string, newUser: User, refreshToken?: string) => {
    localStorage.setItem('token', newToken);
    if (refreshToken) {
      localStorage.setItem('refresh_token', refreshToken);
    }
    localStorage.setItem('user', JSON.stringify(newUser));
    setToken(newToken);
    setUser(newUser);
  };

  const logout = () => {
    const refreshToken = localStorage.getItem('refresh_token');
    if (token) {
      api.post('/auth/logout', refreshToken ? { refresh_token: refreshToken } : {}).catch(() => {});
    }
    clearSession();
  };

  const hasPermission = useCallback(
    (permission: string): boolean => {
      if (!user) return false;
      if (user.role?.name === 'super_admin') return true;
      const perms = user.permissions || user.role?.permissions || [];
      return perms.includes(permission);
    },
    [user]
  );

  return (
    <AuthContext.Provider value={{ user, token, login, logout, hasPermission, isAuthenticated: !!token }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
