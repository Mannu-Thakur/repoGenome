import useGraphStore from './useGraphStore';
import { create } from 'zustand';
import { Repository, IndexJob } from '../types';

export type ThemeMode = 'dark' | 'light' | 'light-dark' | 'three-color';

interface AppState {
  activeRepository: Repository | null;
  activeJob: IndexJob | null;
  repositories: Repository[];
  token: string | null;
  sessionId: number;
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
  setToken: (token: string | null, refreshing?: boolean) => void;
  syncSession: () => void;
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

export const useAppStore = create<AppState>((set, get) => ({
  activeRepository: null,
  activeJob: null,
  repositories: [],
  token: safeGetStorage('token'),
  sessionId: 0,
  isConnectModalOpen: false,
  isMobileSidebarOpen: false,
  isSidebarCollapsed: initialCollapsed,
  activeTab: 'repositories',
  themeMode: initialTheme,
  riskCount: 0,
  selectedImpactTarget: '',
  selectedGraphNodeId: '',
  wsConnected: false,
  
  setActiveRepository: (repo) => {
    if (repo?.id === get().activeRepository?.id) return set({ activeRepository: repo });
    useGraphStore.setState(useGraphStore.getInitialState());
    set({ activeRepository: repo, activeJob: null, selectedGraphNodeId: '',
      selectedImpactTarget: '', riskCount: 0 });
  },
  setActiveJob: (job) => set({ activeJob: job }),
  setRepositories: (repos) => {
    const active = get().activeRepository;
    if (active) get().setActiveRepository(repos.find(r => r.id === active.id) ?? repos[0] ?? null);
    set({ repositories: repos });
  },
  syncSession: () => {
    // Read the latest value. Queued storage events may already be obsolete.
    const token = safeGetStorage('token');
    if (token !== get().token) resetSession(token);
  },
  setToken: (token, refreshing = false) => {
    safeSetStorage('token', token);
    if (refreshing) return set({ token });
    if (!token) safeSetStorage('refresh_token', null);
    resetSession(token);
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

function resetSession(token: string | null) {
  useGraphStore.setState(useGraphStore.getInitialState());
  useAppStore.setState(state => ({
    token, sessionId: state.sessionId + 1, repositories: [], activeRepository: null,
    activeJob: null, selectedGraphNodeId: '', selectedImpactTarget: '', riskCount: 0,
    isConnectModalOpen: false, isMobileSidebarOpen: false, wsConnected: false
  }));
}

export default useAppStore;


