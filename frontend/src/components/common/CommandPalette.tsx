import React, { useState, useEffect, useRef } from 'react';
import {
  Search,
  GitBranch,
  Bot,
  Zap,
  Server,
  AlertTriangle,
  BookOpen,
  Sun,
  Moon,
  Sparkles,
  Command,
  X,
  ArrowRight,
  FolderGit2
} from 'lucide-react';
import useAppStore from '../../store/useAppStore';

interface CommandPaletteProps {
  isOpen: boolean;
  onClose: () => void;
  onOpenDocs: () => void;
}

interface CommandItem {
  id: string;
  category: 'Navigation' | 'Actions' | 'Theme';
  title: string;
  description: string;
  icon: React.ReactNode;
  action: () => void;
  badge?: string;
}

export const CommandPalette: React.FC<CommandPaletteProps> = ({ isOpen, onClose, onOpenDocs }) => {
  const [query, setQuery] = useState('');
  const [selectedIndex, setSelectedIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  
  const setActiveTab = useAppStore((state) => state.setActiveTab);
  const setThemeMode = useAppStore((state) => state.setThemeMode);
  const repositories = useAppStore((state) => state.repositories);
  const setActiveRepository = useAppStore((state) => state.setActiveRepository);

  useEffect(() => {
    if (isOpen) {
      setQuery('');
      setSelectedIndex(0);
      setTimeout(() => inputRef.current?.focus(), 50);
    }
  }, [isOpen]);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (!isOpen) return;
      if (e.key === 'Escape') {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  useEffect(() => {
    if (isOpen) document.getElementById('command-' + selectedIndex)?.scrollIntoView({ block: 'nearest' });
  }, [isOpen, selectedIndex, query]);

  if (!isOpen) return null;

  const commandItems: CommandItem[] = [
    {
      id: 'nav-graph',
      category: 'Navigation',
      title: 'Graph Explorer',
      description: 'Explore multi-dimensional dependency graph & architectural layers',
      icon: <GitBranch style={{ width: 16, height: 16, color: '#38bdf8' }} />,
      action: () => { setActiveTab('graph-explorer'); onClose(); },
      badge: 'Tab'
    },
    {
      id: 'nav-ai',
      category: 'Navigation',
      title: 'AI Architecture Assistant',
      description: 'Chat with AI agent about system design, code smells & refactoring',
      icon: <Bot style={{ width: 16, height: 16, color: '#c084fc' }} />,
      action: () => { setActiveTab('ai-assistant'); onClose(); },
      badge: 'Tab'
    },
    {
      id: 'nav-impact',
      category: 'Navigation',
      title: 'Ripple Impact Analyzer',
      description: 'Simulate blast radius and downstream dependency impact of changes',
      icon: <Zap style={{ width: 16, height: 16, color: '#f59e0b' }} />,
      action: () => { setActiveTab('impact-analysis'); onClose(); },
      badge: 'Tab'
    },
    {
      id: 'nav-api',
      category: 'Navigation',
      title: 'API Matrix',
      description: 'View full endpoint matrix, backend routes, handlers & DB connections',
      icon: <Server style={{ width: 16, height: 16, color: '#34d399' }} />,
      action: () => { setActiveTab('api-matrix'); onClose(); },
      badge: 'Tab'
    },
    {
      id: 'nav-risks',
      category: 'Navigation',
      title: 'Architectural Risks & Smells',
      description: 'Inspect structural coupling, circular dependencies, and high-risk nodes',
      icon: <AlertTriangle style={{ width: 16, height: 16, color: '#f43f5e' }} />,
      action: () => { setActiveTab('risk-analysis'); onClose(); },
      badge: 'Tab'
    },
    {
      id: 'nav-repos',
      category: 'Navigation',
      title: 'Repositories & Connection Deck',
      description: 'Connect new codebases or switch active analyzed repository',
      icon: <FolderGit2 style={{ width: 16, height: 16, color: '#60a5fa' }} />,
      action: () => { setActiveTab('repositories'); onClose(); },
      badge: 'Tab'
    },
    {
      id: 'nav-code-intel',
      category: 'Navigation',
      title: 'Symbols, History & Audit',
      description: 'Search indexed AST symbols, browse git commits, and inspect audit events',
      icon: <GitBranch style={{ width: 16, height: 16, color: '#22d3ee' }} />,
      action: () => { setActiveTab('code-intel'); onClose(); },
      badge: 'Tab'
    },
    {
      id: 'nav-settings',
      category: 'Navigation',
      title: 'Account & Workspace Settings',
      description: 'Manage authentication, profile, API keys, and organizations',
      icon: <Server style={{ width: 16, height: 16, color: '#94a3b8' }} />,
      action: () => { setActiveTab('settings'); onClose(); },
      badge: 'Tab'
    },
    {
      id: 'action-docs',
      category: 'Actions',
      title: 'Open System Documentation',
      description: 'Read architectural documentation, algorithm specs & API reference',
      icon: <BookOpen style={{ width: 16, height: 16, color: '#38bdf8' }} />,
      action: () => { onOpenDocs(); onClose(); },
      badge: 'Docs'
    },
    {
      id: 'theme-three-color',
      category: 'Theme',
      title: 'Theme: Signature Three-Color',
      description: 'Set dark futuristic aesthetic (#262a2b, #404548, #52585c)',
      icon: <Sparkles style={{ width: 16, height: 16, color: '#a855f7' }} />,
      action: () => { setThemeMode('three-color'); onClose(); },
      badge: 'Theme'
    },
    {
      id: 'theme-light',
      category: 'Theme',
      title: 'Theme: Crisp Light',
      description: 'Switch to ultra-clear light background theme',
      icon: <Sun style={{ width: 16, height: 16, color: '#f59e0b' }} />,
      action: () => { setThemeMode('light'); onClose(); },
      badge: 'Theme'
    },
    {
      id: 'theme-dark',
      category: 'Theme',
      title: 'Theme: Pure Dark',
      description: 'Switch to deep void dark background theme',
      icon: <Moon style={{ width: 16, height: 16, color: '#94a3b8' }} />,
      action: () => { setThemeMode('dark'); onClose(); },
      badge: 'Theme'
    }
  ];

  // Append repositories if search matches
  repositories.forEach((repo) => {
    commandItems.push({
      id: `repo-${repo.id}`,
      category: 'Actions',
      title: `Switch Repo: ${repo.name}`,
      description: `Branch: ${repo.branch || (repo.source_type === 'archive' ? 'ZIP archive' : 'repository default')} • ${repo.stats?.files ? `${repo.stats.files} files indexed` : 'Connected'}`,
      icon: <GitBranch style={{ width: 16, height: 16, color: '#10b981' }} />,
      action: () => { setActiveRepository(repo); onClose(); },
      badge: 'Repo'
    });
  });

  const filteredItems = commandItems.filter(item =>
    item.title.toLowerCase().includes(query.toLowerCase()) ||
    item.description.toLowerCase().includes(query.toLowerCase()) ||
    item.category.toLowerCase().includes(query.toLowerCase())
  );

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      setSelectedIndex((prev) => (prev + 1) % (filteredItems.length || 1));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setSelectedIndex((prev) => (prev - 1 + filteredItems.length) % (filteredItems.length || 1));
    } else if (e.key === 'Enter') {
      e.preventDefault();
      if (filteredItems[selectedIndex]) {
        filteredItems[selectedIndex].action();
      }
    }
  };

  return (
    <div
      className="command-palette-backdrop"
      onClick={onClose}
      style={{
        position: 'fixed',
        inset: 0,
        backgroundColor: 'rgba(3, 8, 18, 0.65)',
        backdropFilter: 'blur(20px) saturate(180%)',
        WebkitBackdropFilter: 'blur(20px) saturate(180%)',
        zIndex: 999,
        display: 'flex',
        alignItems: 'flex-start',
        justifyContent: 'center',
        paddingTop: '10vh',
        animation: 'fadeIn 0.15s ease-out'
      }}
    >
      {/* 100% Pure Glassmorphism Modal Chassis - Spacious & Sleek */}
      <div
        className="pure-glass-panel" role="dialog" aria-modal="true" aria-label="Command palette"
        onClick={(e) => e.stopPropagation()}
        style={{
          width: '92%',
          maxWidth: '680px', maxHeight: '85dvh', overflowWrap: 'anywhere',
          display: 'flex',
          flexDirection: 'column'
        }}
      >
        {/* Search Bar Input Header */}
        <div
          className="pure-glass-header"
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '16px',
            padding: '20px 26px'
          }}
        >
          <Search style={{ width: 20, height: 20, color: '#38bdf8', flexShrink: 0 }} />
          <input
            ref={inputRef}
            role="combobox" aria-label="Search commands" aria-expanded="true"
            aria-controls="command-list"
            aria-activedescendant={filteredItems[selectedIndex] ? 'command-' + selectedIndex : undefined}
            type="text"
            placeholder="Type a command or search architecture..."
            value={query}
            onChange={(e) => { setQuery(e.target.value); setSelectedIndex(0); }}
            onKeyDown={handleKeyDown}
            style={{
              flex: 1,
              background: 'none',
              border: 'none',
              outline: 'none',
              color: 'var(--text-primary)',
              fontSize: '16px',
              fontFamily: 'inherit',
              fontWeight: 500
            }}
          />
          <div className="pure-glass-badge" style={{ fontFamily: 'monospace', fontSize: '11px', color: 'var(--text-muted)', padding: '4px 10px' }}>
            ESC
          </div>
          <button
            onClick={onClose}
            style={{
              background: 'rgba(255, 255, 255, 0.08)',
              border: '1px solid rgba(255, 255, 255, 0.15)',
              borderRadius: '10px',
              color: 'var(--text-muted)',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              padding: '6px',
              transition: 'all 0.15s ease'
            }}
            title="Close Command Palette"
          >
            <X style={{ width: 16, height: 16 }} />
          </button>
        </div>

        {/* Results List - Clean Spacious Gaps */}
        <div role="listbox" id="command-list" aria-label="Commands" style={{ maxHeight: '440px', overflowY: 'auto', padding: '14px 16px', display: 'flex', flexDirection: 'column', gap: 10 }}>
          {filteredItems.length === 0 ? (
            <div style={{ padding: '40px', textAlign: 'center', color: 'var(--text-muted)', fontSize: '14px' }}>
              No commands or tools matching &quot;{query}&quot;
            </div>
          ) : (
            filteredItems.map((item, idx) => {
              const isSelected = idx === selectedIndex;
              return (
                <div
                  key={item.id} id={'command-' + idx} role="option" aria-selected={isSelected}
                  onClick={item.action}
                  onMouseMove={() => setSelectedIndex(idx)}
                  className={`pure-glass-item ${isSelected ? 'pure-glass-item-active' : ''}`}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '16px',
                    padding: '14px 18px',
                    cursor: 'pointer'
                  }}
                >
                  <div className="pure-glass-icon-orb">
                    {item.icon}
                  </div>
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                      <span style={{ fontSize: '14px', fontWeight: 600, color: 'var(--text-primary)', lineHeight: 1.3 }}>
                        {item.title}
                      </span>
                      {item.badge && (
                        <span className="pure-glass-badge">
                          {item.badge}
                        </span>
                      )}
                    </div>
                    <div
                      style={{
                        fontSize: '12px',
                        color: isSelected ? 'var(--text-primary)' : 'var(--text-secondary)',
                        whiteSpace: 'nowrap',
                        overflow: 'hidden',
                        textOverflow: 'ellipsis',
                        marginTop: '3px',
                        lineHeight: 1.4,
                        opacity: isSelected ? 0.95 : 0.75
                      }}
                    >
                      {item.description}
                    </div>
                  </div>
                  {isSelected && (
                    <ArrowRight style={{ width: 16, height: 16, color: 'rgba(255, 255, 255, 0.85)', flexShrink: 0 }} />
                  )}
                </div>
              );
            })
          )}
        </div>

        {/* Footer Info */}
        <div
          className="pure-glass-footer"
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            padding: '14px 24px',
            fontSize: '11px',
            color: 'var(--text-muted)'
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
            <span className="pure-glass-badge" style={{ fontSize: 10, padding: '3px 8px' }}>↑↓ Navigate</span>
            <span className="pure-glass-badge" style={{ fontSize: 10, padding: '3px 8px' }}>↵ Select</span>
            <span className="pure-glass-badge" style={{ fontSize: 10, padding: '3px 8px' }}>ESC Close</span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontWeight: 600, color: 'var(--accent)' }}>
            <Command style={{ width: 13, height: 13 }} />
            <span>RepoGenome Command Engine</span>
          </div>
        </div>
      </div>
    </div>
  );
};

export default CommandPalette;
