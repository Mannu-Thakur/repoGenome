import React, { ReactNode, useEffect, useRef } from 'react';
import { Navbar } from './Navbar';
import { Sidebar } from './Sidebar';
import useAppStore from '../../store/useAppStore';
import { connectJobWebSocket } from '../../api/websocket';
import { listRepositories } from '../../api/repos';
import { listIndexes, isJobActive } from '../../api/indexes';

interface MainLayoutProps {
  children: ReactNode;
}

export const MainLayout: React.FC<MainLayoutProps> = ({ children }) => {
  const isMobileSidebarOpen = useAppStore((state) => state.isMobileSidebarOpen);
  const setIsMobileSidebarOpen = useAppStore((state) => state.setIsMobileSidebarOpen);
  const activeRepository = useAppStore((state) => state.activeRepository);
  const token = useAppStore((state) => state.token);
  const activeTab = useAppStore((state) => state.activeTab);
  const mainRef = useRef<HTMLElement>(null);

  useEffect(() => {
    if (!isMobileSidebarOpen) return;
    const close = () => setIsMobileSidebarOpen(false);
    const onKey = (event: KeyboardEvent) => { if (event.key === 'Escape') close(); };
    const desktop = window.matchMedia('(min-width: 769px)');
    desktop.addEventListener('change', close);
    document.addEventListener('keydown', onKey);
    return () => {
      desktop.removeEventListener('change', close);
      document.removeEventListener('keydown', onKey);
    };
  }, [isMobileSidebarOpen, setIsMobileSidebarOpen]);

  const isFullHeightView = activeTab === 'ai-assistant' || activeTab === 'graph-explorer';

  useEffect(() => {
    const id = activeRepository?.id;
    const session = useAppStore.getState().sessionId;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;
    const refresh = async () => {
      const repos = await listRepositories();
      if (!cancelled && useAppStore.getState().sessionId === session) {
        useAppStore.getState().setRepositories(repos);
      }
    };
    const cleanup = connectJobWebSocket(id, (event) => {
      if (event.type === 'job_progress' && ['completed','failed','cancelled'].includes(String(event.status).toLowerCase())) {
        void refresh().catch(() => {});
      }
    });
    // Recover terminal updates when a connection drops or the initial event was missed.
    const poll = async () => {
      try {
        if (id) {
          const [job] = await listIndexes(id, 1);
          if (!cancelled && job && useAppStore.getState().sessionId === session) {
            const current = useAppStore.getState().activeJob;
            if (job.job_id !== current?.id || job.status.toLowerCase() !== current?.status.toLowerCase()) {
              useAppStore.getState().setActiveJob({id: job.job_id, repo_id:id, status:job.status, progress:job.progress, current_step:job.current_stage || job.status});
              if (!isJobActive(job.status)) await refresh();
            }
          }
        }
        // A list refresh also picks up jobs belonging to other accessible repositories.
        if (!cancelled && document.visibilityState === 'visible') await refresh();
      } catch { /* The view preserves its previous data and retries. */ }
      finally {
        if (!cancelled) timer = setTimeout(poll, 10000);
      }
    };
    if (id) timer = setTimeout(poll, 3000);
    return () => { cancelled = true; clearTimeout(timer); cleanup(); };
  }, [activeRepository?.id, token]);

  useEffect(() => {
    if (mainRef.current) {
      mainRef.current.scrollTop = 0;
    }
    window.scrollTo(0, 0);
  }, [activeTab]);

  return (
    <div className="app-shell">
      {/* Floating Glassmorphic Ambient Aurora Backdrop */}
      <div className="aurora-backdrop" aria-hidden="true">
        <div className="aurora-blob aurora-blob-1" />
        <div className="aurora-blob aurora-blob-2" />
        <div className="aurora-blob aurora-blob-3" />
        <div className="aurora-grid" />
      </div>

      <Navbar />
      <div className="app-body" style={{ position: 'relative' }}>
        <div
          className={`mobile-sidebar-backdrop ${isMobileSidebarOpen ? 'open' : ''}`}
          onClick={() => setIsMobileSidebarOpen(false)}
          aria-hidden="true"
        />
        <Sidebar />
        <main ref={mainRef} className={`main-content ${isFullHeightView ? 'full-height-view' : ''}`}>
          {children}
        </main>
      </div>
    </div>
  );
};

export default MainLayout;

