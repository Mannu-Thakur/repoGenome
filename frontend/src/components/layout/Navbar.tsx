import React, { useState, useRef, useEffect } from 'react';
import {
  BookOpen,
  ChevronDown,
  Check,
  GitBranch,
  Menu,
  X,
  Sun,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  Bot,
  Plus,
  FolderGit2,
  UserCircle2
} from 'lucide-react';
import useAppStore from '../../store/useAppStore';
import { isJobActive } from '../../api/indexes';
import { listRepositories } from '../../api/repos';
import DocsModal from '../common/DocsModal';
import Logo from '../common/Logo';
import CommandPalette from '../common/CommandPalette';

export const Navbar: React.FC = () => {
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [repoSearch, setRepoSearch] = useState('');
  const [isDocsOpen, setIsDocsOpen] = useState(false);
  const [isCmdOpen, setIsCmdOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);
  const repoSearchInputRef = useRef<HTMLInputElement>(null);
  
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
  const onRepositories = useAppStore(state => state.activeTab === 'repositories');
  const token = useAppStore((state) => state.token);

  useEffect(() => {
    if (onRepositories) return;
    const initial = useAppStore.getState().repositories;
    let isMounted = true;
    listRepositories()
      .then((data) => {
        if (isMounted && useAppStore.getState().repositories === initial && Array.isArray(data)) {
          setRepositories(data);
          if (!useAppStore.getState().activeRepository && data.length) {
            setActiveRepository(data[0]);
          }
        }
      })
      .catch(() => {});
    return () => { isMounted = false; };
  }, [token, onRepositories]);

  useEffect(() => {
    const onClickOutside = (e: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setDropdownOpen(false);
      }
    };
    document.addEventListener('mousedown', onClickOutside);
    return () => document.removeEventListener('mousedown', onClickOutside);
  }, []);

  useEffect(() => {
    if (dropdownOpen) {
      setRepoSearch('');
      setTimeout(() => repoSearchInputRef.current?.focus(), 50);
    }
  }, [dropdownOpen]);

  // Global Command Palette Shortcut Listener (⌘K / Ctrl+K / ?)
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setDropdownOpen(false);
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'b' &&
          !['INPUT', 'TEXTAREA'].includes((e.target as HTMLElement)?.tagName)) {
        e.preventDefault();
        toggleSidebarCollapsed();
      } else if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setIsCmdOpen((prev) => !prev);
      } else if (e.key === '?' && !['INPUT', 'TEXTAREA'].includes((e.target as HTMLElement)?.tagName)) {
        e.preventDefault();
        setIsDocsOpen(true);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  const currentRepoName = activeRepository?.name || 'Select Repository';
  const filteredRepos = repositories.filter(r => r.name.toLowerCase().includes(repoSearch.toLowerCase()));

  // Check if a background indexing job is actively running in progress
  const isJobRunning = activeJob &&
    activeJob.repo_id === activeRepository?.id && isJobActive(activeJob.status) &&
    typeof activeJob.progress === 'number' &&
    activeJob.progress < 100;

  return (
    <>
      <header className="glass-navbar">
        {/* ================= LEFT ZONE: BRAND & CONTEXT HUB ================= */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexShrink: 0 }}>
          {/* Desktop Sidebar Collapse Toggle */}
          <button
            onClick={toggleSidebarCollapsed}
            aria-label={isSidebarCollapsed ? 'Expand Sidebar' : 'Collapse Sidebar'}
            className="hide-on-mobile neo-btn"
            title={isSidebarCollapsed ? 'Expand Sidebar (⌘B)' : 'Collapse Sidebar (⌘B)'}
            style={{ width: 36, height: 36, padding: 0 }}
          >
            {isSidebarCollapsed ? (
              <PanelLeftOpen style={{ width: 16, height: 16 }} />
            ) : (
              <PanelLeftClose style={{ width: 16, height: 16 }} />
            )}
          </button>

          {/* Mobile Navigation Toggle */}
          <button
            onClick={toggleMobileSidebar}
            aria-label={isMobileSidebarOpen ? 'Close Menu' : 'Open Menu'}
            className="show-on-mobile-only"
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              width: 36,
              height: 36,
              background: 'rgba(255, 255, 255, 0.05)',
              border: '1px solid rgba(255, 255, 255, 0.1)',
              borderRadius: '10px',
              color: 'var(--text-primary)',
              cursor: 'pointer',
              flexShrink: 0
            }}
          >
            {isMobileSidebarOpen ? <X style={{ width: 17, height: 17 }} /> : <Menu style={{ width: 17, height: 17 }} />}
          </button>

          {/* High-Tech Logo Hub */}
          <Logo onClick={() => setActiveTab('repositories')} />

          {/* Breadcrumb Slash Separator */}
          <span className="nav-breadcrumb-slash hide-on-mobile">/</span>

          {/* Scope & Repository Context Switcher Dropdown (No truncation cutoff) */}
          <div className="repo-switcher" ref={dropdownRef} style={{ position: 'relative', flexShrink: 0 }}>
            <button
              className="dropdown-trigger"
              aria-expanded={dropdownOpen}
              aria-label="Select Repository Context"
              onClick={() => setDropdownOpen(!dropdownOpen)}
              title="Switch active codebase context"
              style={{ minWidth: 160, maxWidth: 260 }}
            >
              <span className="repo-icon">
                <FolderGit2 style={{ width: 13, height: 13, color: '#34d399' }} />
              </span>
              <span
                style={{
                  flex: 1,
                  textOverflow: 'ellipsis',
                  overflow: 'hidden',
                  whiteSpace: 'nowrap',
                  textAlign: 'left',
                  fontWeight: 600
                }}
              >
                {currentRepoName}
              </span>
              {activeRepository?.branch && <span className="branch-badge hide-on-mobile">{activeRepository.branch}</span>}
              <ChevronDown
                style={{
                  width: 13,
                  height: 13,
                  color: 'var(--text-muted)',
                  transition: 'transform 0.2s',
                  transform: dropdownOpen ? 'rotate(180deg)' : 'rotate(0deg)',
                  flexShrink: 0
                }}
              />
            </button>

            {dropdownOpen && (
              <div className="dropdown-menu">
                {/* Search input filter inside dropdown */}
                <div style={{ padding: '4px 6px 8px 6px' }}>
                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: '8px',
                      padding: '6px 10px',
                      background: 'rgba(255, 255, 255, 0.05)',
                      border: '1px solid rgba(255, 255, 255, 0.08)',
                      borderRadius: '8px'
                    }}
                  >
                    <Search style={{ width: 13, height: 13, color: 'var(--text-muted)' }} />
                    <input
                      ref={repoSearchInputRef}
                      type="text"
                      placeholder="Filter repositories..."
                      value={repoSearch}
                      onChange={(e) => setRepoSearch(e.target.value)}
                      style={{
                        width: '100%',
                        background: 'none',
                        border: 'none',
                        outline: 'none',
                        color: 'var(--text-primary)',
                        fontSize: '12px',
                        fontFamily: 'inherit'
                      }}
                    />
                  </div>
                </div>

                <div
                  style={{
                    padding: '4px 10px 6px 10px',
                    fontSize: '10px',
                    fontWeight: 700,
                    color: 'var(--text-muted)',
                    letterSpacing: '0.06em',
                    textTransform: 'uppercase',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between'
                  }}
                >
                  <span>Repositories ({filteredRepos.length})</span>
                  <span style={{ fontSize: '10px', color: '#34d399' }}>Live Telemetry</span>
                </div>

                {filteredRepos.length === 0 ? (
                  <div style={{ padding: '16px', fontSize: 12, color: 'var(--text-muted)', textAlign: 'center' }}>
                    No repositories matching &quot;{repoSearch}&quot;
                  </div>
                ) : (
                  filteredRepos.map((repo) => (
                    <button
                      key={repo.id}
                      className={`dropdown-item ${activeRepository?.id === repo.id ? 'selected' : ''}`}
                      onClick={() => {
                        setActiveRepository(repo);
                        setDropdownOpen(false);
                      }}
                    >
                      <GitBranch style={{ width: 13, height: 13, flexShrink: 0, color: activeRepository?.id === repo.id ? '#34d399' : 'var(--text-muted)' }} />
                      <span style={{ flex: 1, textOverflow: 'ellipsis', overflow: 'hidden', whiteSpace: 'nowrap' }}>
                        {repo.name}
                      </span>
                      {activeRepository?.id === repo.id ? (
                        <Check style={{ width: 13, height: 13, color: '#38bdf8', marginLeft: 'auto' }} />
                      ) : (
                        <span className="item-meta">{repo.branch}</span>
                      )}
                    </button>
                  ))
                )}

                <div style={{ borderTop: '1px solid rgba(255, 255, 255, 0.08)', marginTop: 4, paddingTop: 4 }}>
                  <button
                    className="dropdown-item"
                    onClick={() => {
                      setActiveTab('repositories');
                      setDropdownOpen(false);
                    }}
                    style={{ color: '#38bdf8', fontWeight: 600 }}
                  >
                    <Plus style={{ width: 13, height: 13, flexShrink: 0 }} />
                    <span>Connect / Import Codebase...</span>
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>

        {/* ================= CENTER ZONE: COMMAND SEARCH CAPSULE ================= */}
        <div className="hide-on-mobile" style={{ flex: 1, display: 'flex', justifyContent: 'center', alignItems: 'center', padding: '0 12px', minWidth: 0 }}>
          <div
            className="cmd-search-capsule"
            onClick={() => setIsCmdOpen(true)}
            role="button"
            tabIndex={0}
            aria-label="Open Command Palette Search"
            onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') setIsCmdOpen(true); }}
          >
            <Search style={{ width: 14, height: 14, color: '#38bdf8', flexShrink: 0 }} />
            <span style={{ flex: 1, overflow: 'hidden', whiteSpace: 'nowrap', textOverflow: 'ellipsis' }}>
              Search architecture, symbols...
            </span>
            <span className="cmd-shortcut-badge">⌘K</span>
          </div>
        </div>

        {/* ================= RIGHT ZONE: OPERATIONS, THEME & ACTIONS HUB ================= */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexShrink: 0 }}>
          {/* Active Indexing Job Progress Badge */}
          {isJobRunning && (
            <div className="status-pill hide-on-mobile" title={`Analysis progress: ${activeJob.progress}%`}>
              <span className="pulse-dot" style={{ background: '#38bdf8', boxShadow: '0 0 8px #38bdf8' }} />
              <span>Indexing</span>
              <span style={{ fontWeight: 700, color: '#38bdf8' }}>{activeJob.progress}%</span>
            </div>
          )}

          {/* Unified System Health WebSocket Live Capsule */}
          <div
            className="live-health-capsule"
            title={wsConnected ? 'WebSocket Stream Active • Real-time telemetry connected' : 'Connecting to telemetry server...'}
          >
            <span
              className={wsConnected ? 'pulse-ring' : ''}
              style={{
                width: 7,
                height: 7,
                borderRadius: '50%',
                background: wsConnected ? '#34d399' : '#f59e0b'
              }}
            />
            <span className="hide-on-mobile">{wsConnected ? 'Live' : 'Offline'}</span>
          </div>

          {/* Micro 3-State Theme Switcher Segmented Control */}
          <div className="theme-switcher-pill" title="Customize theme aesthetic">
            <button
              className={`theme-toggle-btn ${themeMode === 'three-color' ? 'active' : ''}`}
              onClick={() => setThemeMode('three-color')}
              title="Signature Three-Color Theme (#262a2b, #404548, #52585c)"
              aria-label="Signature Three-Color Dark Theme"
            >
              <div style={{ display: 'flex', width: 14, height: 10, borderRadius: 2, overflow: 'hidden', border: '1px solid rgba(255,255,255,0.4)' }}>
                <div style={{ flex: 1, background: '#262a2b' }} />
                <div style={{ flex: 1, background: '#404548' }} />
                <div style={{ flex: 1, background: '#52585c' }} />
              </div>
            </button>

            <button
              className={`theme-toggle-btn ${themeMode === 'dark' ? 'active' : ''}`}
              onClick={() => setThemeMode('dark')}
              title="Deep Space Dark Theme"
              aria-label="Deep Space Dark Theme"
            >
              <Moon style={{ width: 12, height: 12 }} />
            </button>

            <button
              className={`theme-toggle-btn ${themeMode === 'light' ? 'active' : ''}`}
              onClick={() => setThemeMode('light')}
              title="Crisp Light Theme"
              aria-label="Crisp Light Theme"
            >
              <Sun style={{ width: 12, height: 12 }} />
            </button>
          </div>

          {/* Quick AI Assistant Shortcut */}
          <button
            onClick={() => setActiveTab('ai-assistant')}
            className="neo-btn hide-on-mobile"
            title="Launch AI Architecture Assistant"
            aria-label="Launch AI Architecture Assistant"
          >
            <Bot style={{ width: 14, height: 14, color: '#c084fc' }} />
            <span style={{ fontSize: 11 }}>AI</span>
          </button>

          {/* Quick Account & Settings Shortcut */}
          <button
            onClick={() => setActiveTab('settings')}
            className="neo-btn hide-on-mobile"
            title={token ? 'Account & Workspace Settings (Signed In)' : 'Sign In / Workspace Settings'}
            aria-label="Account and Workspace Settings"
          >
            <UserCircle2 style={{ width: 14, height: 14, color: token ? '#34d399' : 'var(--text-secondary)' }} />
            <span style={{ fontSize: 11 }}>{token ? 'Account' : 'Sign In'}</span>
          </button>

          {/* Documentation Trigger Button */}
          <button
            onClick={() => setIsDocsOpen(true)}
            className="neo-btn"
            title="Open System Documentation (?)"
            aria-label="Open System Documentation"
          >
            <BookOpen style={{ width: 14, height: 14, color: '#38bdf8' }} />
            <span className="hide-on-mobile" style={{ fontSize: 12 }}>Docs</span>
            <span
              className="hide-on-mobile"
              style={{
                fontSize: 10,
                opacity: 0.6,
                padding: '1px 4px',
                borderRadius: 3,
                background: 'rgba(255,255,255,0.06)',
                fontFamily: 'monospace'
              }}
            >
              ?
            </span>
          </button>
        </div>
      </header>

      {/* Interactive Command Palette Modal */}
      <CommandPalette
        isOpen={isCmdOpen}
        onClose={() => setIsCmdOpen(false)}
        onOpenDocs={() => setIsDocsOpen(true)}
      />

      {/* System Documentation Modal */}
      <DocsModal isOpen={isDocsOpen} onClose={() => setIsDocsOpen(false)} />
    </>
  );
};

export default Navbar;
