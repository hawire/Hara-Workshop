import { create } from 'zustand';
import { User } from '../types';
import { adminApi } from '../services/api';

interface AuthState {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  isInitialized: boolean;
  login: (email: string, password: string) => Promise<User>;
  register: (data: any) => Promise<User>;
  logout: () => Promise<void>;
  initAuth: () => Promise<void>;
  updateUser: (user: User) => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  isAuthenticated: false,
  isLoading: false,
  isInitialized: false,

  login: async (email, password) => {
    set({ isLoading: true });
    try {
      const res = await adminApi.login({ email, password });
      const { access, refresh, user } = res.data;
      localStorage.setItem('access_token', access);
      localStorage.setItem('refresh_token', refresh);
      set({ user, isAuthenticated: true, isLoading: false, isInitialized: true });
      return user;
    } catch (err) {
      set({ isLoading: false });
      throw err;
    }
  },

  register: async () => {
    throw new Error('Public registration is disabled.');
  },

  logout: async () => {
    const refreshToken = (() => {
      try {
        return localStorage.getItem('refresh_token');
      } catch {
        return null;
      }
    })();
    try {
      if (localStorage.getItem('access_token')) {
        await adminApi.logout(refreshToken);
      }
    } catch {
      // Proceed with local sign-out even if token already expired
    } finally {
      try {
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
      } catch {}
      set({ user: null, isAuthenticated: false, isLoading: false, isInitialized: true });
    }
  },

  initAuth: async () => {
    const token = (() => {
      try {
        return localStorage.getItem('access_token');
      } catch {
        return null;
      }
    })();

    if (!token) {
      set({ user: null, isAuthenticated: false, isLoading: false, isInitialized: true });
      return;
    }

    try {
      const res = await adminApi.getMe();
      const userData = res.data;
      if (userData && (userData.role === 'ADMIN' || userData.is_staff)) {
        set({ user: userData, isAuthenticated: true, isLoading: false, isInitialized: true });
      } else {
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        set({ user: null, isAuthenticated: false, isLoading: false, isInitialized: true });
      }
    } catch {
      try {
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
      } catch {}
      set({ user: null, isAuthenticated: false, isLoading: false, isInitialized: true });
    }
  },

  updateUser: (user) => set({ user }),
}));
