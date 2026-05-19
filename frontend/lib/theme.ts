import { create } from 'zustand';

interface ThemeState {
  theme: 'dark' | 'light';
  setTheme: (theme: 'dark' | 'light') => void;
}

export const useThemeStore = create<ThemeState>()((set) => ({
  theme: 'dark',
  setTheme: (theme) => set({ theme }),
}));

export function useTheme() {
  const { theme, setTheme } = useThemeStore();

  const toggle = () => {
    const next = theme === 'dark' ? 'light' : 'dark';
    setTheme(next);
    document.documentElement.setAttribute('data-theme', next);
    localStorage.setItem('theme', next);
  };

  const init = () => {
    if (typeof window === 'undefined') return;
    const saved = localStorage.getItem('theme') as 'dark' | 'light' | null;
    const resolved = saved ?? 'dark';
    setTheme(resolved);
    document.documentElement.setAttribute('data-theme', resolved);
  };

  return { theme, toggle, init };
}
