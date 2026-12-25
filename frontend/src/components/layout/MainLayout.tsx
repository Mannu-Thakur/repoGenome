import React, { ReactNode, useEffect, useRef } from 'react';
import { Navbar } from './Navbar';
import { Sidebar } from './Sidebar';
import useAppStore from '../../store/useAppStore';
import { connectJobWebSocket } from '../../api/websocket';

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

  const isFullHeightView = activeTab === 'ai-assistant' || activeTab === 'graph-explorer';

  useEffect(() => {
    const cleanup = connectJobWebSocket(activeRepository?.id);
    return () => cleanup();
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

