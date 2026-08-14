import React, { useState, useEffect } from 'react';
import { Plus, FileCode2, Cpu, GitGraph, ShieldAlert, Trash2, AlertTriangle, X } from 'lucide-react';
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

  const fetchRepos = () => {
    setLoading(true);
    listRepositories()
      .then((data) => {
        if (Array.isArray(data)) {
          const mapped = data.map((r: any) => ({
            id: r.id,
            name: r.name,
            url: r.url,
            status: (r.stats && r.stats.symbols > 0) ? 'Indexed' : 'Connected',
            statusType: 'success',
            date: r.created_at ? new Date(r.created_at).toLocaleDateString() : 'Recently',
            commit: 'main',
            hash: r.id ? String(r.id).slice(0, 7) : 'head',
            stats: r.stats || { files: 0, symbols: 0, apis: 0, risks: 0 }
          }));
          setRepoList(mapped);
          setRepositories(data as any);
        }
      })
      .catch(() => {
        setRepoList([]);
      })
      .finally(() => {
        setLoading(false);
      });
  };

  useEffect(() => {
    fetchRepos();
  }, []);

  const handleSelectRepo = (repo: any) => {
    setActiveRepository(repo);
    setActiveTab('graph-explorer');
  };

  const handleConfirmDelete = async () => {
    if (!repoToDelete?.id) return;
    setIsDeleting(true);
    try {
      await deleteRepository(repoToDelete.id);
      
      const updatedList = repoList.filter((r) => r.id !== repoToDelete.id);
      setRepoList(updatedList);
      setRepositories(updatedList as any);

      // If active repo deleted, switch to first remaining
      if (activeRepository?.id === repoToDelete.id) {
        setActiveRepository(updatedList.length > 0 ? updatedList[0] : null);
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
    { label: 'Connected Repos', value: String(repoList.length), icon: FileCode2, accentColor: 'var(--accent)', accentSubtle: 'var(--accent-subtle)' },
    { label: 'Total Symbols', value: repoList.reduce((acc, r) => acc + (r.stats?.symbols || 0), 0).toLocaleString(), icon: Cpu, accentColor: 'var(--cyan)', accentSubtle: 'var(--cyan-subtle)' },
    { label: 'Graph Nodes', value: repoList.reduce((acc, r) => acc + (r.stats?.files || 0), 0).toLocaleString(), icon: GitGraph, accentColor: 'var(--emerald)', accentSubtle: 'var(--emerald-subtle)' },
    { label: 'Risk Hotspots', value: repoList.reduce((acc, r) => acc + (r.stats?.risks || 0), 0).toLocaleString(), icon: ShieldAlert, accentColor: 'var(--rose)', accentSubtle: 'var(--rose-subtle)' },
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
      <div className="section-header animate-fade-in">
        <div className="section-header-left">
          <h1 className="section-title">Repositories</h1>
          <p className="section-subtitle">Manage connected codebases, graph indices, and disconnect unwanted repositories.</p>
        </div>
        <button className="btn-primary" onClick={() => setIsConnectModalOpen(true)}>
          <Plus style={{ width: 15, height: 15 }} />
          Connect Repository
        </button>
      </div>

      {/* Feedback Toast */}
      {feedbackMsg && (
        <div style={{ marginBottom: 16, padding: '10px 14px', borderRadius: 'var(--radius-md)', background: 'rgba(16, 185, 129, 0.15)', border: '1px solid rgba(16, 185, 129, 0.3)', color: '#34d399', fontSize: 13, display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <span>{feedbackMsg}</span>
          <button onClick={() => setFeedbackMsg(null)} style={{ background: 'none', border: 'none', color: '#34d399', cursor: 'pointer' }}><X style={{ width: 14, height: 14 }} /></button>
        </div>
      )}

      {/* Stats grid */}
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
              style={{ cursor: 'pointer', '--stat-accent': stat.accentColor, '--stat-accent-subtle': stat.accentSubtle } as React.CSSProperties}
              title={`Click to view ${stat.label}`}
            >
              <div style={{ position: 'relative' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 10 }}>
                  <Icon style={{ width: 15, height: 15, color: stat.accentColor }} />
                  <span className="stat-label" style={{ marginBottom: 0 }}>{stat.label}</span>
                </div>
                <div className="stat-value">{stat.value}</div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Filter and Search Bar */}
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

      {/* Connected repositories table */}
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
                  <td className="cell-name">{repo.name}</td>
                  <td>
                    <span className={`badge badge-${repo.statusType || 'success'}`}>
                      <span className="badge-dot" />
                      {repo.status}
                    </span>
                  </td>
                  <td>{repo.date}</td>
                  <td>
                    <span style={{ color: 'var(--text-secondary)' }}>{repo.commit}</span>
                    {' '}
                    <span className="cell-commit">({repo.hash})</span>
                  </td>
                  <td className="cell-actions" style={{ textAlign: 'right' }}>
                    <div style={{ display: 'flex', gap: 6, justifyContent: 'flex-end', alignItems: 'center' }}>
                      <button 
                        onClick={() => handleSelectRepo(repo)} 
                        className="btn-ghost" 
                        style={{ padding: '6px 12px', fontSize: 12 }}
                      >
                        View Graph
                      </button>
                      <button 
                        onClick={() => {
                          setActiveRepository(repo);
                          setActiveTab('risk-analysis');
                        }} 
                        className="btn-ghost" 
                        style={{ padding: '6px 12px', fontSize: 12, color: 'var(--amber)' }}
                      >
                        Risks
                      </button>
                      <button 
                        onClick={() => setRepoToDelete(repo)} 
                        className="btn-ghost" 
                        style={{ padding: '6px 10px', fontSize: 12, color: '#f87171', borderColor: 'rgba(248, 113, 113, 0.2)' }}
                        title={`Disconnect ${repo.name}`}
                      >
                        <Trash2 style={{ width: 13, height: 13 }} />
                        <span>Disconnect</span>
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Disconnect Confirmation Modal */}
      {repoToDelete && (
        <div style={{ position: 'fixed', inset: 0, background: 'rgba(0, 0, 0, 0.75)', backdropFilter: 'blur(16px)', WebkitBackdropFilter: 'blur(16px)', zIndex: 999, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 16 }}>
          <div style={{ width: '100%', maxWidth: 440, background: 'var(--glass-bg)', border: '1px solid var(--glass-border-hover)', borderRadius: 'var(--radius-lg)', padding: 24, boxShadow: 'var(--glass-shadow-lg)' }} className="glass-panel animate-fade-in">
            <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
              <div style={{ width: 40, height: 40, borderRadius: '50%', background: 'rgba(239, 68, 68, 0.15)', border: '1px solid rgba(239, 68, 68, 0.3)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#f87171' }}>
                <AlertTriangle style={{ width: 20, height: 20 }} />
              </div>
              <div>
                <h3 style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>Disconnect Repository</h3>
                <span style={{ fontSize: 12, color: 'var(--text-tertiary)' }}>This action will unindex the codebase</span>
              </div>
            </div>

            <p style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.5, marginBottom: 20 }}>
              Are you sure you want to disconnect <strong>"{repoToDelete.name}"</strong>? Its dependency graph, symbols, and risk telemetry will be removed from your active workspace.
            </p>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10 }}>
              <button
                onClick={() => setRepoToDelete(null)}
                disabled={isDeleting}
                className="btn-ghost"
                style={{ padding: '8px 16px', fontSize: 13 }}
              >
                Cancel
              </button>
              <button
                onClick={handleConfirmDelete}
                disabled={isDeleting}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 6,
                  padding: '8px 16px',
                  borderRadius: 'var(--radius-md)',
                  background: 'linear-gradient(135deg, #ef4444 0%, #dc2626 100%)',
                  color: '#ffffff',
                  border: 'none',
                  fontSize: 13,
                  fontWeight: 600,
                  cursor: isDeleting ? 'not-allowed' : 'pointer',
                  boxShadow: '0 4px 14px rgba(239, 68, 68, 0.4)'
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
