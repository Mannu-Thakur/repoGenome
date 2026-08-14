import React, { useState, useRef, useEffect } from 'react';
import { BookOpen, ChevronDown, Check, GitBranch, Menu, X, Sun, PanelLeftClose, PanelLeftOpen } from 'lucide-react';
import useAppStore from '../../store/useAppStore';
import { listRepositories } from '../../api/repos';
import DocsModal from '../common/DocsModal';
import Logo from '../common/Logo';

export const Navbar: React.FC = () => {
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [isDocsOpen, setIsDocsOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);
  
  const activeRepository = useAppStore((state) => state.activeRepository);
  const setActiveRepository = useAppStore((state) => state.setActiveRepository);
  const repositories = useAppStore((state) => state.repositories);
  const setRepositories = useAppStore((state) => state.setRepositories);
  const setActiveTab = useAppStore((state) => state.setActiveTab);
  const activeJob = useAppStore((state) => state.activeJob);
  const isMobileSidebarOpen = useAppStore((state) => state.isMobileSidebarOpen);
  const toggleMobileSidebar = useAppStore((state) => state.toggleMobileSidebar);
  const isSidebarCollapsed = useAppStore((state) => state.isSidebarCollapsed);
  const toggleSidebarCollapsed = useAppStore((state) => state.toggleSidebarCollapsed);
  const themeMode = useAppStore((state) => state.themeMode);
  const setThemeMode = useAppStore((state) => state.setThemeMode);
  const wsConnected = useAppStore((state) => state.wsConnected);

  useEffect(() => {
    let isMounted = true;
    listRepositories()
      .then((data) => {
        if (isMounted && Array.isArray(data) && data.length > 0) {
          setRepositories(data);
          if (!activeRepository) {
            setActiveRepository(data[0]);
          }
        }
      })
      .catch(() => {});
    return () => { isMounted = false; };
  }, []);

  useEffect(() => {
    const onClickOutside = (e: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setDropdownOpen(false);
      }
    };
    document.addEventListener('mousedown', onClickOutside);
    return () => document.removeEventListener('mousedown', onClickOutside);
  }, []);

  const currentRepoName = activeRepository?.name || 'repoGenome/backend';

  return (
    <>
      <header className="glass-navbar">
        {/* Left section */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px', minWidth: 0 }}>
          {/* Desktop Sidebar Collapse Toggle */}
          <button
            onClick={toggleSidebarCollapsed}
            aria-label={isSidebarCollapsed ? 'Expand Sidebar' : 'Collapse Sidebar'}
            className="hide-on-mobile"
            title={isSidebarCollapsed ? 'Expand Sidebar' : 'Collapse Sidebar'}
            style={{
              alignItems: 'center',
              justifyContent: 'center',
              width: 32,
              height: 32,
              background: 'var(--glass-bg)',
              border: '1px solid var(--glass-border)',
              borderRadius: 'var(--radius-md)',
              color: 'var(--text-secondary)',
              cursor: 'pointer',
              flexShrink: 0,
              transition: 'all var(--t-fast)'
            }}
          >
            {isSidebarCollapsed ? <PanelLeftOpen style={{ width: 16, height: 16 }} /> : <PanelLeftClose style={{ width: 16, height: 16 }} />}
          </button>

          {/* Mobile Sidebar Hamburger Toggle (Hidden on Desktop) */}
          <button
            onClick={toggleMobileSidebar}
            aria-label={isMobileSidebarOpen ? 'Close Navigation Menu' : 'Open Navigation Menu'}
            className="show-on-mobile-only"
            style={{
              alignItems: 'center',
              justifyContent: 'center',
              width: 32,
              height: 32,
              background: 'var(--glass-bg)',
              border: '1px solid var(--glass-border)',
              borderRadius: 'var(--radius-md)',
              color: 'var(--text-primary)',
              cursor: 'pointer',
              flexShrink: 0
            }}
          >
            {isMobileSidebarOpen ? <X style={{ width: 16, height: 16 }} /> : <Menu style={{ width: 16, height: 16 }} />}
          </button>

          {/* High-Tech Logo */}
          <Logo onClick={() => setActiveTab('repositories')} />

          {/* Repo dropdown */}
          <div ref={dropdownRef} style={{ position: 'relative', marginLeft: '4px', flexShrink: 1, minWidth: 0 }}>
            <button
              className="dropdown-trigger"
              aria-expanded={dropdownOpen}
              aria-label="Select Repository"
              onClick={() => setDropdownOpen(!dropdownOpen)}
              style={{ minWidth: 150, maxWidth: 220 }}
            >
              <span className="repo-icon" style={{ display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                <GitBranch style={{ width: 12, height: 12, color: 'var(--emerald)' }} />
              </span>
              <span style={{ flex: 1, textOverflow: 'ellipsis', overflow: 'hidden', whiteSpace: 'nowrap' }}>{currentRepoName}</span>
              <ChevronDown style={{
                width: 13,
                height: 13,
                color: 'var(--text-muted)',
                transition: 'transform 0.2s',
                transform: dropdownOpen ? 'rotate(180deg)' : 'rotate(0deg)'
              }} />
            </button>

            {dropdownOpen && (
              <div className="dropdown-menu">
                {repositories.length === 0 ? (
                  <div style={{ padding: '8px 12px', fontSize: 12, color: 'var(--text-muted)' }}>
                    Loading repositories...
                  </div>
                ) : (
                  <>
                    {repositories.map(repo => (
                      <button
                        key={repo.id}
                        className={`dropdown-item ${activeRepository?.id === repo.id ? 'selected' : ''}`}
                        onClick={() => { setActiveRepository(repo); setDropdownOpen(false); }}
                      >
                        <GitBranch style={{ width: 13, height: 13, flexShrink: 0, opacity: 0.5 }} />
                        <span style={{ flex: 1, textOverflow: 'ellipsis', overflow: 'hidden', whiteSpace: 'nowrap' }}>{repo.name}</span>
                        {activeRepository?.id === repo.id ? (
                          <Check style={{ width: 13, height: 13, color: 'var(--accent)', marginLeft: 'auto' }} />
                        ) : (
                          <span className="item-meta">main</span>
                        )}
                      </button>
                    ))}
                    <div style={{ borderTop: '1px solid var(--glass-border)', marginTop: 4, paddingTop: 4 }}>
                      <button
                        className="dropdown-item"
                        onClick={() => { setActiveTab('repositories'); setDropdownOpen(false); }}
                        style={{ color: 'var(--accent)', fontWeight: 600 }}
                      >
                        <GitBranch style={{ width: 13, height: 13, flexShrink: 0 }} />
                        <span>Manage / Disconnect Repos...</span>
                      </button>
                    </div>
                  </>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Right section */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexShrink: 0 }}>
          {/* Active job pill */}
          {activeJob && (
            <div className="status-pill hide-on-mobile">
              <span className="pulse-dot" />
              <span>{activeJob.status}</span>
              <span style={{ fontWeight: 700 }}>{activeJob.progress}%</span>
            </div>
          )}

          {/* Live WebSocket Indicator */}
          <div className="live-chip">
            <span className="dot" style={{ background: wsConnected ? 'var(--emerald)' : 'var(--amber)' }} />
            {wsConnected ? 'Live' : 'Polling'}
          </div>

          {/* Theme Switcher Pill (Three-Color Theme | Dark | Light) */}
          <div className="theme-switcher-pill">
            <button
              className={`theme-toggle-btn ${themeMode === 'three-color' ? 'active' : ''}`}
              onClick={() => setThemeMode('three-color')}
              title="Three-Color Theme (#262a2b, #404548, #52585c)"
              aria-label="Three-Color Theme (#262a2b, #404548, #52585c)"
              style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}
            >
              <div style={{ display: 'flex', width: 14, height: 10, borderRadius: 2, overflow: 'hidden', border: '1px solid rgba(255,255,255,0.4)' }}>
                <div style={{ flex: 1, background: '#262a2b' }} />
                <div style={{ flex: 1, background: '#404548' }} />
                <div style={{ flex: 1, background: '#52585c' }} />
              </div>
            </button>
            <button
              className={`theme-toggle-btn ${themeMode === 'light' ? 'active' : ''}`}
              onClick={() => setThemeMode('light')}
              title="Crisp Pure Light Theme"
              aria-label="Crisp Pure Light Theme"
            >
              <Sun style={{ width: 12, height: 12 }} />
            </button>
          </div>

          {/* Docs */}
          <button
            onClick={() => setIsDocsOpen(true)}
            className="icon-btn hide-on-mobile"
            style={{ fontSize: 12, padding: '5px 10px', gap: 6 }}
          >
            <BookOpen style={{ width: 14, height: 14, color: 'var(--accent-hover)' }} />
            <span>Docs</span>
          </button>
        </div>
      </header>

      <DocsModal isOpen={isDocsOpen} onClose={() => setIsDocsOpen(false)} />
    </>
  );
};

export default Navbar;

