import React, { useState, useEffect } from 'react';
import { Plus, FileCode2, Cpu, GitGraph, ShieldAlert, Trash2, AlertTriangle, X, ExternalLink } from 'lucide-react';
import useAppStore from '../store/useAppStore';
import { listRepositories, deleteRepository } from '../api/repos';

const RepositoriesView: React.FC = () => {
  const setIsConnectModalOpen = useAppStore((state) => state.setIsConnectModalOpen);
  const activeRepository = useAppStore((state) => state.activeRepository);
  const setActiveRepository = useAppStore((state) => state.setActiveRepository);
  const setRepositories = useAppStore((state) => state.setRepositories);
  const setActiveTab = useAppStore((state) => state.setActiveTab);

  const [repoList, setRepoList] = useState<any[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [filterTab, setFilterTab] = useState<'all' | 'indexed' | 'connected'>('all');

  // Disconnect Modal State
  const [repoToDelete, setRepoToDelete] = useState<any | null>(null);
  const [isDeleting, setIsDeleting] = useState<boolean>(false);
  const [feedbackMsg, setFeedbackMsg] = useState<string | null>(null);

  useEffect(() => {
    let isMounted = true;
    setLoading(true);
    listRepositories()
      .then((data) => {
        if (isMounted && Array.isArray(data)) {
          const mapped = data.map((r: any) => ({
            id: r.id,
            name: r.name,
            url: r.url || r.source_url || '',
            status: (r.stats && r.stats.symbols > 0) ? 'Indexed' : 'Connected',
            statusType: 'success',
            date: (() => {
              const raw = r.created_at || r.createdAt;
              if (!raw) return 'Recently';
              const parsed = new Date(raw);
              return !isNaN(parsed.getTime()) ? parsed.toLocaleDateString() : 'Recently';
            })(),
            commit: 'main',
            hash: r.id ? String(r.id).slice(0, 7) : 'head',
            stats: r.stats || { files: 0, symbols: 0, apis: 0, risks: 0 }
          }));
          setRepoList(mapped);
          setRepositories(data);
          if (!activeRepository && data.length > 0) {
            setActiveRepository(data[0]);
          }
        }
      })
      .catch(() => {
        if (isMounted) setRepoList([]);
      })
      .finally(() => {
        if (isMounted) setLoading(false);
      });
    return () => { isMounted = false; };
  }, [setRepositories, setActiveRepository]);

  const handleSelectRepo = (repo: any) => {
    // Look up the full raw API object from the store first; fall back to the mapped display object
    const rawRepo = useAppStore.getState().repositories.find((r) => r.id === repo.id) || {
      id: repo.id,
      name: repo.name,
      url: repo.url,
      source_url: repo.url,
      created_at: repo.date,
      stats: repo.stats,
      status: repo.status,
    };
    setActiveRepository(rawRepo);
    setActiveTab('graph-explorer');
  };

  const handleConfirmDelete = async () => {
    if (!repoToDelete?.id) return;
    setIsDeleting(true);
    try {
      await deleteRepository(repoToDelete.id);
      
      const updatedMappedList = repoList.filter((r) => r.id !== repoToDelete.id);
      setRepoList(updatedMappedList);
      
      const rawRepos = useAppStore.getState().repositories.filter((r) => r.id !== repoToDelete.id);
      setRepositories(rawRepos);

      // If active repo deleted, switch to first remaining
      if (activeRepository?.id === repoToDelete.id) {
        setActiveRepository(rawRepos.length > 0 ? rawRepos[0] : null);
      }

      setFeedbackMsg(`Repository "${repoToDelete.name}" was successfully disconnected.`);
      setTimeout(() => setFeedbackMsg(null), 4000);
    } catch {
      setFeedbackMsg(`Failed to disconnect repository "${repoToDelete.name}".`);
      setTimeout(() => setFeedbackMsg(null), 4000);
    } finally {
      setIsDeleting(false);
      setRepoToDelete(null);
    }
  };

  const dynamicStats = [
    { label: 'Connected Repos', value: String(repoList.length), icon: FileCode2, accentColor: '#38bdf8' },
    { label: 'Total Symbols', value: repoList.reduce((acc, r) => acc + (r.stats?.symbols || 0), 0).toLocaleString(), icon: Cpu, accentColor: '#c084fc' },
    { label: 'Graph Nodes', value: repoList.reduce((acc, r) => acc + (r.stats?.files || 0), 0).toLocaleString(), icon: GitGraph, accentColor: '#34d399' },
    { label: 'Risk Hotspots', value: repoList.reduce((acc, r) => acc + (r.stats?.risks || 0), 0).toLocaleString(), icon: ShieldAlert, accentColor: '#f43f5e' },
  ];

  const filteredRepos = repoList.filter((repo) => {
    const matchesSearch = repo.name.toLowerCase().includes(searchQuery.toLowerCase());
    if (filterTab === 'indexed') return matchesSearch && repo.status === 'Indexed';
    if (filterTab === 'connected') return matchesSearch && repo.status === 'Connected';
    return matchesSearch;
  });

  return (
    <div style={{ width: '100%', maxWidth: 1280, margin: '0 auto', height: '100%', overflowY: 'auto', paddingRight: 4 }}>
      {/* Header */}
      <div className="section-header animate-fade-in" style={{ marginBottom: 24, display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <div className="section-header-left">
          <h1 className="section-title" style={{ fontSize: 24, fontWeight: 800, letterSpacing: '-0.02em', margin: 0 }}>
            Repositories
          </h1>
          <p className="section-subtitle" style={{ fontSize: 13, color: 'var(--text-secondary)', marginTop: 4 }}>
            Manage connected codebases, graph indices, and dependency risks.
          </p>
        </div>
        <button
          className="neo-btn"
          onClick={() => setIsConnectModalOpen(true)}
          style={{
            padding: '8px 18px',
            fontSize: 13,
            color: '#38bdf8',
            background: 'linear-gradient(135deg, rgba(56, 189, 248, 0.18), rgba(14, 165, 233, 0.12))',
            borderColor: 'rgba(56, 189, 248, 0.3)'
          }}
        >
          <Plus style={{ width: 15, height: 15 }} />
          Connect Repository
        </button>
      </div>

      {/* Feedback Toast */}
      {feedbackMsg && (
        <div
          className="neo-card"
          style={{
            marginBottom: 16,
            padding: '12px 16px',
            background: 'rgba(16, 185, 129, 0.1)',
            borderColor: 'rgba(16, 185, 129, 0.3)',
            color: '#34d399',
            fontSize: 13,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between'
          }}
        >
          <span>{feedbackMsg}</span>
          <button onClick={() => setFeedbackMsg(null)} style={{ background: 'none', border: 'none', color: '#34d399', cursor: 'pointer' }}>
            <X style={{ width: 14, height: 14 }} />
          </button>
        </div>
      )}

      {/* Neumorphic Stats Grid */}
      <div className="stats-grid">
        {dynamicStats.map((stat, idx) => {
          const Icon = stat.icon;
          const handleStatClick = () => {
            if (stat.label === 'Risk Hotspots') {
              setActiveTab('risk-analysis');
            } else if (stat.label === 'Graph Nodes' || stat.label === 'Total Symbols') {
              setActiveTab('graph-explorer');
            } else {
              setFilterTab('all');
            }
          };

          return (
            <div
              key={stat.label}
              onClick={handleStatClick}
              className={`stat-card animate-fade-in stagger-${idx + 1}`}
              style={{ cursor: 'pointer' }}
              title={`Click to view ${stat.label}`}
            >
              <div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12 }}>
                  <div
                    style={{
                      width: 28,
                      height: 28,
                      borderRadius: 8,
                      background: 'rgba(255, 255, 255, 0.04)',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      boxShadow: 'inset 1px 1px 3px rgba(0,0,0,0.4)'
                    }}
                  >
                    <Icon style={{ width: 15, height: 15, color: stat.accentColor }} />
                  </div>
                  <span className="stat-label">{stat.label}</span>
                </div>
                <div className="stat-value" style={{ color: 'var(--text-primary)' }}>{stat.value}</div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Sunken Neumorphic Search & Filter Bar */}
      <div className="filter-bar animate-fade-in stagger-3">
        <div className="search-input-wrap">
          <FileCode2 style={{ width: 15, height: 15, color: 'var(--text-muted)' }} />
          <input
            type="text"
            placeholder="Search repositories..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
        </div>
        <div className="filter-tab-group">
          <button
            className={`filter-tab ${filterTab === 'all' ? 'active' : ''}`}
            onClick={() => setFilterTab('all')}
          >
            All ({repoList.length})
          </button>
          <button
            className={`filter-tab ${filterTab === 'indexed' ? 'active' : ''}`}
            onClick={() => setFilterTab('indexed')}
          >
            Indexed
          </button>
          <button
            className={`filter-tab ${filterTab === 'connected' ? 'active' : ''}`}
            onClick={() => setFilterTab('connected')}
          >
            Connected
          </button>
        </div>
      </div>

      {/* Connected Repositories Table Card */}
      <div className="glass-table-wrap animate-fade-in stagger-4">
        <div className="glass-table-title">
          <h2>Connected Repositories</h2>
          <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>
            {loading ? 'Loading...' : `Showing ${filteredRepos.length} of ${repoList.length} repositories`}
          </span>
        </div>
        {filteredRepos.length === 0 && !loading ? (
          <div style={{ padding: 48, textAlign: 'center', color: 'var(--text-muted)' }}>
            <FileCode2 style={{ width: 38, height: 38, margin: '0 auto 12px', opacity: 0.4 }} />
            <p style={{ fontSize: 14, fontWeight: 600, margin: 0, color: 'var(--text-secondary)' }}>No matching repositories found.</p>
            <p style={{ fontSize: 12, marginTop: 4 }}>Try adjusting your search query or connect a new repository.</p>
          </div>
        ) : (
          <table className="glass-table">
            <thead>
              <tr>
                <th>Repository</th>
                <th>Status</th>
                <th>Last Indexed</th>
                <th>Latest Branch / Commit</th>
                <th style={{ textAlign: 'right' }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filteredRepos.map((repo, idx) => (
                <tr key={repo.id || idx}>
                  <td className="cell-name" style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <FileCode2 style={{ width: 15, height: 15, color: '#38bdf8' }} />
                      <span>{repo.name}</span>
                    </div>
                  </td>
                  <td>
                    <span className="live-health-capsule">
                      <span className="pulse-ring" />
                      {repo.status}
                    </span>
                  </td>
                  <td style={{ fontSize: 13, color: 'var(--text-secondary)' }}>{repo.date}</td>
                  <td>
                    <span style={{ color: 'var(--text-secondary)', fontWeight: 500 }}>{repo.commit}</span>
                    {' '}
                    <span style={{ fontSize: 11, fontFamily: 'monospace', color: 'var(--text-muted)' }}>({repo.hash})</span>
                  </td>
                  <td className="cell-actions" style={{ textAlign: 'right' }}>
                    <div style={{ display: 'flex', gap: 8, justifyContent: 'flex-end', alignItems: 'center' }}>
                      <button
                        className="neo-btn"
                        onClick={() => handleSelectRepo(repo)}
                        style={{ color: '#38bdf8', padding: '5px 12px', fontSize: 12 }}
                      >
                        <ExternalLink style={{ width: 12, height: 12 }} />
                        View Graph
                      </button>
                      <button
                        className="neo-btn"
                        onClick={() => {
                          setActiveRepository(repo);
                          setActiveTab('risk-analysis');
                        }}
                        style={{ color: '#fbbf24', padding: '5px 12px', fontSize: 12 }}
                      >
                        Risks
                      </button>
                      <button
                        className="neo-btn"
                        onClick={() => setRepoToDelete(repo)}
                        style={{ color: '#fb7185', padding: '5px 12px', fontSize: 12 }}
                        title={`Disconnect ${repo.name}`}
                      >
                        <Trash2 style={{ width: 12, height: 12 }} />
                        Disconnect
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Neumorphic Disconnect Confirmation Modal */}
      {repoToDelete && (
        <div
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(5, 10, 20, 0.75)',
            backdropFilter: 'blur(16px)',
            WebkitBackdropFilter: 'blur(16px)',
            zIndex: 999,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: 16
          }}
        >
          <div
            style={{
              width: '100%',
              maxWidth: 440,
              background: '#1e2227',
              border: '1px solid rgba(255, 255, 255, 0.08)',
              borderRadius: '16px',
              padding: 24,
              boxShadow: '8px 8px 30px rgba(0, 0, 0, 0.6), -4px -4px 16px rgba(255, 255, 255, 0.02)'
            }}
            className="animate-fade-in"
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
              <div
                style={{
                  width: 42,
                  height: 42,
                  borderRadius: '12px',
                  background: 'rgba(244, 63, 94, 0.1)',
                  border: '1px solid rgba(244, 63, 94, 0.3)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  color: '#fb7185',
                  boxShadow: 'inset 2px 2px 4px rgba(0,0,0,0.4)'
                }}
              >
                <AlertTriangle style={{ width: 20, height: 20 }} />
              </div>
              <div>
                <h3 style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>Disconnect Repository</h3>
                <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>Unindex codebase telemetry</span>
              </div>
            </div>

            <p style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.5, marginBottom: 24 }}>
              Are you sure you want to disconnect <strong>&quot;{repoToDelete.name}&quot;</strong>? Its dependency graph, AST symbols, and risk telemetry will be removed from your active workspace.
            </p>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10 }}>
              <button
                onClick={() => setRepoToDelete(null)}
                disabled={isDeleting}
                className="neo-btn"
                style={{ padding: '8px 16px', fontSize: 13 }}
              >
                Cancel
              </button>
              <button
                onClick={handleConfirmDelete}
                disabled={isDeleting}
                className="neo-btn"
                style={{
                  padding: '8px 16px',
                  fontSize: 13,
                  color: '#ffffff',
                  background: 'linear-gradient(135deg, #ef4444 0%, #dc2626 100%)',
                  borderColor: 'rgba(239, 68, 68, 0.4)'
                }}
              >
                {isDeleting ? 'Disconnecting...' : 'Confirm Disconnect'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default RepositoriesView;
