import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import { DashboardFilters } from './api';
import { subDays, format } from 'date-fns';

// ─── Auth Store ───────────────────────────────────────────────────────────

interface AuthState {
  token: string | null;
  user: any | null;
  setAuth: (token: string, user: any) => void;
  logout: () => void;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      token: null,
      user: null,
      setAuth: (token, user) => {
        localStorage.setItem('token', token);
        set({ token, user });
      },
      logout: () => {
        localStorage.removeItem('token');
        set({ token: null, user: null });
        window.location.href = '/login';
      },
    }),
    { name: 'auth-storage' },
  ),
);

// ─── Filters Store ────────────────────────────────────────────────────────

interface FilterState {
  filters: DashboardFilters;
  setFilter: (key: keyof DashboardFilters, value: string | undefined) => void;
  setFilters: (filters: DashboardFilters) => void;
  resetFilters: () => void;
}

const defaultFilters: DashboardFilters = {
  dataInicio: format(subDays(new Date(), 30), 'yyyy-MM-dd'),
  dataFim: format(new Date(), 'yyyy-MM-dd'),
};

export const useFiltersStore = create<FilterState>()((set) => ({
  filters: defaultFilters,

  setFilter: (key, value) =>
    set((state) => ({
      filters: { ...state.filters, [key]: value },
    })),

  setFilters: (filters) => set({ filters }),

  resetFilters: () => set({ filters: defaultFilters }),
}));

// ─── UI Store ─────────────────────────────────────────────────────────────

interface UIState {
  sidebarOpen: boolean;
  toggleSidebar: () => void;
  activeTab: string;
  setActiveTab: (tab: string) => void;
  isRefreshing: boolean;
  setRefreshing: (v: boolean) => void;
}

export const useUIStore = create<UIState>()((set) => ({
  sidebarOpen: true,
  toggleSidebar: () => set((s) => ({ sidebarOpen: !s.sidebarOpen })),
  activeTab: 'overview',
  setActiveTab: (tab) => set({ activeTab: tab }),
  isRefreshing: false,
  setRefreshing: (v) => set({ isRefreshing: v }),
}));
