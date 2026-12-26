import { create } from 'zustand';
import { Repository, IndexJob } from '../types';

export type ThemeMode = 'dark' | 'light' | 'light-dark' | 'three-color';

interface AppState {
  activeRepository: Repository | null;
  activeJob: IndexJob | null;
  repositories: Repository[];
  token: string | null;
  isConnectModalOpen: boolean;
  isMobileSidebarOpen: boolean;
  isSidebarCollapsed: boolean;
  activeTab: string;
  themeMode: ThemeMode;
  riskCount: number;
  selectedImpactTarget: string;
  selectedGraphNodeId: string;
  wsConnected: boolean;
  setActiveRepository: (repo: Repository | null) => void;
  setActiveJob: (job: IndexJob | null) => void;
  setRepositories: (repos: Repository[]) => void;
  setToken: (token: string | null) => void;
  setIsConnectModalOpen: (isOpen: boolean) => void;
  setIsMobileSidebarOpen: (isOpen: boolean) => void;
  toggleMobileSidebar: () => void;
  toggleSidebarCollapsed: () => void;
  setActiveTab: (tab: string) => void;
  setThemeMode: (mode: ThemeMode) => void;
  setRiskCount: (count: number) => void;
  setSelectedImpactTarget: (target: string) => void;
  setSelectedGraphNodeId: (nodeId: string) => void;
  setWsConnected: (connected: boolean) => void;
}

const safeGetStorage = (key: string): string | null => {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
};

const safeSetStorage = (key: string, value: string | null) => {
  try {
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, value);
  } catch {
    // Ignore storage quota or access errors
  }
};

const initialTheme = (safeGetStorage('repogenome_theme') as ThemeMode) || 'three-color';
const initialCollapsed = safeGetStorage('repogenome_sidebar_collapsed') === 'true';

const applyTheme = (mode: ThemeMode) => {
  if (typeof document !== 'undefined') {
    document.documentElement.setAttribute('data-theme', mode);
    const isDark = mode === 'dark' || mode === 'three-color' || mode === 'light-dark';
    document.documentElement.classList.toggle('dark', isDark);
  }
};

applyTheme(initialTheme);

export const useAppStore = create<AppState>((set) => ({
  activeRepository: null,
  activeJob: null,
  repositories: [],
  token: safeGetStorage('token'),
  isConnectModalOpen: false,
  isMobileSidebarOpen: false,
  isSidebarCollapsed: initialCollapsed,
  activeTab: 'repositories',
  themeMode: initialTheme,
  riskCount: 0,
  selectedImpactTarget: '',
  selectedGraphNodeId: '',
  wsConnected: false,
  
  setActiveRepository: (repo) => set({ activeRepository: repo }),
  setActiveJob: (job) => set({ activeJob: job }),
  setRepositories: (repos) => set({ repositories: repos }),
  setToken: (token) => {
    safeSetStorage('token', token);
    set({ token });
  },
  setIsConnectModalOpen: (isOpen) => set({ isConnectModalOpen: isOpen }),
  setIsMobileSidebarOpen: (isOpen) => set({ isMobileSidebarOpen: isOpen }),
  toggleMobileSidebar: () => set((state) => ({ isMobileSidebarOpen: !state.isMobileSidebarOpen })),
  toggleSidebarCollapsed: () => set((state) => {
    const nextState = !state.isSidebarCollapsed;
    safeSetStorage('repogenome_sidebar_collapsed', String(nextState));
    return { isSidebarCollapsed: nextState };
  }),
  setActiveTab: (tab) => set({ activeTab: tab, isMobileSidebarOpen: false }),
  setThemeMode: (mode) => {
    safeSetStorage('repogenome_theme', mode);
    applyTheme(mode);
    set({ themeMode: mode });
  },
  setRiskCount: (count) => set({ riskCount: count }),
  setSelectedImpactTarget: (target) => set({ selectedImpactTarget: target }),
  setSelectedGraphNodeId: (nodeId) => set({ selectedGraphNodeId: nodeId }),
  setWsConnected: (connected) => set({ wsConnected: connected })
}));

export default useAppStore;


