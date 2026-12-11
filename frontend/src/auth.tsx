
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from 'react';
import { api, getCsrfToken } from './api';
import type { AuthResponse, User } from './types';

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (identifier: string, password: string, employee?: boolean, privacyConsent?: boolean) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshUser = useCallback(async () => {
    try {
      await getCsrfToken();
      const response = await api.get('/auth/me/');
      setUser(response.data.user ?? response.data);
    } catch {
      setUser(null);
    }
  }, []);

  const login = async (identifier: string, password: string, employee = false, privacyConsent = false) => {
    await getCsrfToken();
    const response = employee
      ? await api.post<AuthResponse>('/auth/employee/login/', { employee_number: identifier, password, privacy_consent: privacyConsent })
      : await api.post<AuthResponse>('/auth/login/', { username: identifier, password });

    const authenticatedUser = response.data.user;
    setUser(authenticatedUser);
  };

  const logout = async () => {
    try {
      await api.post('/auth/logout/');
    } finally {
      setUser(null);
    }
  };

  useEffect(() => {
    refreshUser().finally(() => {
      setLoading(false);
    });
  }, [refreshUser]);

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        login,
        logout,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);

  if (!context) {
    throw new Error('useAuth должен использоваться внутри AuthProvider');
  }

  return context;
}
