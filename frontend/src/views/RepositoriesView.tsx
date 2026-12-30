import React, { useState, useEffect, useCallback, useRef } from 'react';
import {
  Plus,
  FileCode2,
  Cpu,
  GitGraph,
  ShieldAlert,
  Trash2,
  AlertTriangle,
  X,
  ExternalLink,
  RefreshCw,
  History,
  Ban
} from 'lucide-react';
import useAppStore from '../store/useAppStore';
import { listRepositories, deleteRepository } from '../api/repos';
import { triggerIndex, listIndexes, getJob, cancelJob, isJobActive, BackendIndexJob } from '../api/indexes';
import { PipelineProgress, PipelineStage, PipelineStatus } from '../components/ingestion/PipelineProgress';

export const mapRepoToDisplay = (r: any) => ({
  id: r.id,
  name: r.name,
  url: r.url || r.source_url || '',
  status: r.stats?.last_indexed_at || r.stats?.files > 0 || r.stats?.symbols > 0 ? 'Indexed' : 'Connected',
  statusType: 'success',
  date: (() => {
    const raw = r.stats?.last_indexed_at;
    if (!raw) return '—';
    const parsed = new Date(raw);
    return !isNaN(parsed.getTime()) ? parsed.toLocaleDateString() : 'Unavailable';
  })(),
  branch: r.branch || (r.source_type === 'archive' ? 'ZIP archive' : '—'),
  archive: r.source_type === 'archive',
  stats: r.stats || { files: 0, symbols: 0, apis: 0, risks: 0 }
});

const buildStagesFromJob = (job: BackendIndexJob | null): PipelineStage[] => {
  const status = (job?.status || 'queued').toLowerCase();
  const progress = job?.progress ?? 0;

  const toStageStatus = (doneAt: number, activeStates: string[]): PipelineStatus => {
    if (status === 'completed') return 'COMPLETED';
    if (status === 'failed' || status === 'cancelled') {
      if (progress >= doneAt) return 'COMPLETED';
      return 'FAILED';
    }
    if (activeStates.includes(status)) return 'RUNNING';
    if (progress >= doneAt) return 'COMPLETED';
    return 'PENDING';
  };

  return [
    {
      id: 'clone',
      name: 'Source Preparation & Clone',
      status: toStageStatus(25, ['queued', 'cloning']),
      progress: status === 'cloning' ? Math.min(100, progress * 3) : undefined,
      detail: status === 'cloning' ? 'Cloning or locating repository source...' : undefined
    },
    {
      id: 'parse',
      name: 'AST Parsing & Symbol Extraction',
      status: toStageStatus(80, ['parsing', 'analyzing', 'building_graph', 'analyzing_risks']),
      progress: status === 'parsing' ? Math.min(100, progress) : undefined,
      detail: job?.files_processed ? `${job.files_processed} files processed` : undefined
    },
    {
      id: 'finalize',
      name: 'Graph Persistence & Finalization',
      status: toStageStatus(100, ['building_index']),
      detail: job?.symbols_extracted ? `${job.symbols_extracted} symbols, ${job.graph_edges_created || 0} edges` : undefined
    }
  ];
};

const RepositoriesView: React.FC = () => {
  const setIsConnectModalOpen = useAppStore((state) => state.setIsConnectModalOpen);
  const activeRepository = useAppStore((state) => state.activeRepository);
  const setActiveRepository = useAppStore((state) => state.setActiveRepository);
  const setRepositories = useAppStore((state) => state.setRepositories);
  const setActiveTab = useAppStore((state) => state.setActiveTab);
  const setActiveJob = useAppStore((state) => state.setActiveJob);

  const repositories = useAppStore(state => state.repositories);
  const repoList = repositories.map(mapRepoToDisplay);
  const requestId = useRef(0);
  const historyRequest = useRef(0);
  const sessionId = useAppStore(state => state.sessionId);
  const [loading, setLoading] = useState<boolean>(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [filterTab, setFilterTab] = useState<'all' | 'indexed' | 'connected'>('all');

  const [repoToDelete, setRepoToDelete] = useState<any | null>(null);
  const [isDeleting, setIsDeleting] = useState<boolean>(false);
  const [feedbackMsg, setFeedbackMsg] = useState<{ text: string; type: 'success' | 'error' } | null>(null);

  // Indexing Jobs Modal State
  const [jobsRepo, setJobsRepo] = useState<any | null>(null);
  const [jobs, setJobs] = useState<BackendIndexJob[]>([]);
  const [jobError, setJobError] = useState('');
  const [jobsLoading, setJobsLoading] = useState(false);
  const [reindexingId, setReindexingId] = useState<string | null>(null);

  const showFeedback = (text: string, type: 'success' | 'error' = 'success') => {
    setFeedbackMsg({ text, type });
    setTimeout(() => setFeedbackMsg(null), 4500);
  };

  const refreshRepositories = useCallback(async () => {
    const request = ++requestId.current;
    try {
      const data = await listRepositories();
      if (request !== requestId.current) return;
      if (Array.isArray(data)) {
        setRepositories(data);
        setLoadError(null);
        if (!useAppStore.getState().activeRepository && data.length > 0) {
          setActiveRepository(data[0]);
        }
      }
    } catch (err: any) {
      if (request !== requestId.current) return;
      setLoadError(err?.message || 'Unable to load repositories from the backend.');
    } finally {
      if (request === requestId.current) setLoading(false);
    }
  }, [setRepositories, setActiveRepository]);

  useEffect(() => {
    setJobsRepo(null);
    setRepoToDelete(null);
    setLoading(true);
    refreshRepositories();
    return () => { requestId.current++; historyRequest.current++; };
  }, [refreshRepositories, sessionId]);

  // Each history request and poll belongs to one open dialog.
  useEffect(() => {
    const latest = jobs[0];
    if (!jobsRepo || latest?.repository_id !== jobsRepo.id || !isJobActive(latest.status)) return;
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      try {
        const updated = await getJob(latest.job_id);
        if (stopped) return;
        setJobs(prev => prev.map(j => j.job_id === updated.job_id ? updated : j));
        if (useAppStore.getState().activeRepository?.id === updated.repository_id) {
          setActiveJob({
            id: updated.job_id, repo_id: updated.repository_id, status: updated.status,
            progress: updated.progress, current_step: updated.current_stage || updated.status
          });
        }
        if (!isJobActive(updated.status)) refreshRepositories();
      } catch {
        if (!stopped) timer = setTimeout(poll, 3000);
      }
    };
    timer = setTimeout(poll, 1500);
    return () => { stopped = true; clearTimeout(timer); };
  }, [jobsRepo, jobs, setActiveJob, refreshRepositories]);

  const getRawRepo = (repo: any) =>
    useAppStore.getState().repositories.find((r) => r.id === repo.id) || {
      id: repo.id,
      name: repo.name,
      url: repo.url,
      source_url: repo.url,
      created_at: repo.created_at,
      stats: repo.stats,
      status: repo.status
    };

  const handleSelectRepo = (repo: any, targetTab = 'graph-explorer') => {
    setActiveRepository(getRawRepo(repo));
    setActiveTab(targetTab);
  };

  const openJobsModal = async (repo: any, submitted?: BackendIndexJob) => {
    const request = ++historyRequest.current;
    setJobError('');
    setJobsRepo(repo);
    setJobs(submitted ? [submitted] : []);
    setJobsLoading(!submitted);
    try {
      const list = await listIndexes(repo.id);
      if (request !== historyRequest.current) return;
      setJobs(current => {
        if (!submitted) return list;
        const first = current.find(j => j.job_id === submitted.job_id) ?? submitted;
        const latest = list.find(j => j.job_id === submitted.job_id);
        const live = latest && isJobActive(first.status) &&
          (!isJobActive(latest.status) || latest.progress >= first.progress) ? latest : first;
        return [live, ...list.filter(j => j.job_id !== submitted.job_id)];
      });
    } catch (err: any) {
      if (request === historyRequest.current) setJobError(err?.message || 'Failed to load index jobs.');
    } finally {
      if (request === historyRequest.current) setJobsLoading(false);
    }
  };

  const handleTriggerReindex = async (repo: any) => {
    const request = ++historyRequest.current;
    setReindexingId(repo.id);
    try {
      const job = await triggerIndex(repo.id);
      if (request !== historyRequest.current) return;
      if (useAppStore.getState().activeRepository?.id === repo.id) {
        setActiveJob({
          id: job.job_id, repo_id: repo.id, status: job.status,
          progress: job.progress, current_step: job.current_stage || 'queued'
        });
      }
      showFeedback(`Re-indexing started for "${repo.name}".`);
      await openJobsModal(repo, job);
    } catch (err: any) {
      showFeedback(err?.message || 'Failed to start indexing.', 'error');
    } finally {
      setReindexingId(null);
    }
  };

  const handleCancelJob = async (jobId: string) => {
    const request = historyRequest.current;
    try {
      const updated = await cancelJob(jobId);
      if (request !== historyRequest.current) return;
      setJobs((prev) => prev.map((j) => (j.job_id === updated.job_id ? updated : j)));
      if (useAppStore.getState().activeJob?.id === updated.job_id) {
        setActiveJob({ id: jobId, repo_id: updated.repository_id, status: updated.status, progress: updated.progress });
      }
      showFeedback('Index job cancelled.');
    } catch (err: any) {
      if (request === historyRequest.current) setJobError(err?.message || 'Failed to cancel job.');
    }
  };

  useEffect(() => {
    if (!jobsRepo && !repoToDelete) return;
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key !== 'Escape' || isDeleting) return;
      historyRequest.current++;
      setJobsRepo(null);
      setRepoToDelete(null);
    };
    document.addEventListener('keydown', closeOnEscape);
    return () => document.removeEventListener('keydown', closeOnEscape);
  }, [jobsRepo, repoToDelete, isDeleting]);

  const handleConfirmDelete = async () => {
    if (!repoToDelete?.id) return;
    setIsDeleting(true);
    try {
      await deleteRepository(repoToDelete.id);

      requestId.current++;
      setLoading(false);

      const rawRepos = useAppStore.getState().repositories.filter((r) => r.id !== repoToDelete.id);
      setRepositories(rawRepos);

      if (activeRepository?.id === repoToDelete.id) {
        setActiveRepository(rawRepos.length > 0 ? rawRepos[0] : null);
      }

      showFeedback(`Repository "${repoToDelete.name}" was successfully disconnected.`);
    } catch {
      showFeedback(`Failed to disconnect repository "${repoToDelete.name}".`, 'error');
    } finally {
      setIsDeleting(false);
      setRepoToDelete(null);
    }
  };

  const dynamicStats = [
    { label: 'Connected Repos', value: String(repoList.length), icon: FileCode2, accentColor: '#38bdf8' },
    { label: 'Total Symbols', value: repoList.reduce((acc, r) => acc + (r.stats?.symbols || 0), 0).toLocaleString(), icon: Cpu, accentColor: '#c084fc' },
    { label: 'Files', value: repoList.reduce((acc, r) => acc + (r.stats?.files || 0), 0).toLocaleString(), icon: GitGraph, accentColor: '#34d399' },
    { label: 'Risk Hotspots', value: repoList.reduce((acc, r) => acc + (r.stats?.risks || 0), 0).toLocaleString(), icon: ShieldAlert, accentColor: '#f43f5e' }
  ];

  const filteredRepos = repoList.filter((repo) => {
    const matchesSearch = repo.name.toLowerCase().includes(searchQuery.toLowerCase());
    if (filterTab === 'indexed') return matchesSearch && repo.status === 'Indexed';
    if (filterTab === 'connected') return matchesSearch && repo.status === 'Connected';
    return matchesSearch;
  });

  const latestJob = jobs[0] || null;
  const jobLogs = jobs.flatMap((j) => {
    const entries = [`[${j.status.toUpperCase()}] Job ${j.job_id.slice(0, 8)} • ${j.progress}% • stage=${j.current_stage || 'queued'}`];
    if (j.error_message) entries.push(`ERROR: ${j.error_message}`);
    if (j.status === 'completed') {
      entries.push(`SUCCESS: ${j.files_processed || 0} files, ${j.symbols_extracted || 0} symbols, ${j.graph_edges_created || 0} edges`);
    }
    return entries;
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
            Manage connected codebases, graph indices, indexing jobs, and dependency risks.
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

      {/* Feedback / Error Banners */}
      {loadError && (
        <div
          className="neo-card"
          style={{
            marginBottom: 16,
            padding: '12px 16px',
            background: 'rgba(244, 63, 94, 0.1)',
            borderColor: 'rgba(244, 63, 94, 0.3)',
            color: '#fb7185',
            fontSize: 13,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between'
          }}
        >
          <span>{loadError}</span>
          <button onClick={refreshRepositories} className="neo-btn" style={{ fontSize: 12, padding: '4px 10px' }}>
            Retry
          </button>
        </div>
      )}

      {feedbackMsg && (
        <div
          className="neo-card"
          style={{
            marginBottom: 16,
            padding: '12px 16px',
            background: feedbackMsg.type === 'error' ? 'rgba(244, 63, 94, 0.1)' : 'rgba(16, 185, 129, 0.1)',
            borderColor: feedbackMsg.type === 'error' ? 'rgba(244, 63, 94, 0.3)' : 'rgba(16, 185, 129, 0.3)',
            color: feedbackMsg.type === 'error' ? '#fb7185' : '#34d399',
            fontSize: 13,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between'
          }}
        >
          <span>{feedbackMsg.text}</span>
          <button onClick={() => setFeedbackMsg(null)} style={{ background: 'none', border: 'none', color: 'inherit', cursor: 'pointer' }}>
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
            } else if (stat.label === 'Files' || stat.label === 'Total Symbols') {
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
                <th>Branch / Source</th>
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
                    <span style={{ color: 'var(--text-secondary)', fontWeight: 500 }}>{repo.branch}</span>
                  </td>
                  <td className="cell-actions" style={{ textAlign: 'right' }}>
                    <div style={{ display: 'flex', gap: 6, justifyContent: 'flex-end', alignItems: 'center', flexWrap: 'wrap' }}>
                      <button
                        className="neo-btn"
                        onClick={() => handleSelectRepo(repo, 'graph-explorer')}
                        style={{ color: '#38bdf8', padding: '5px 10px', fontSize: 12 }}
                      >
                        <ExternalLink style={{ width: 12, height: 12 }} />
                        Graph
                      </button>
                      <button
                        className="neo-btn"
                        onClick={() => handleSelectRepo(repo, 'risk-analysis')}
                        style={{ color: '#fbbf24', padding: '5px 10px', fontSize: 12 }}
                      >
                        Risks
                      </button>
                      <button
                        className="neo-btn"
                        onClick={() => handleTriggerReindex(repo)}
                        disabled={repo.archive || !!reindexingId}
                        style={{ color: '#34d399', padding: '5px 10px', fontSize: 12 }}
                        title={repo.archive ? 'Upload the ZIP again to index it' : `Re-index ${repo.name}`}
                      >
                        <RefreshCw style={{ width: 12, height: 12 }} />
                        {repo.archive ? 'Re-upload required' : reindexingId === repo.id ? 'Starting...' : 'Re-index'}
                      </button>
                      <button
                        className="neo-btn"
                        onClick={() => openJobsModal(repo)}
                        style={{ color: '#c084fc', padding: '5px 10px', fontSize: 12 }}
                        title={`View index jobs for ${repo.name}`}
                      >
                        <History style={{ width: 12, height: 12 }} />
                        Jobs
                      </button>
                      <button
                        className="neo-btn"
                        onClick={() => setRepoToDelete(repo)}
                        style={{ color: '#fb7185', padding: '5px 10px', fontSize: 12 }}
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

      {/* Indexing Jobs & Pipeline Progress Modal */}
      {jobsRepo && (
        <div role="dialog" aria-modal="true" aria-label="Indexing jobs"
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(5, 10, 20, 0.78)',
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
              maxWidth: 820,
              maxHeight: '90vh',
              overflowY: 'auto',
              background: 'var(--bg-secondary)',
              overflowWrap: 'anywhere',
              border: '1px solid rgba(255, 255, 255, 0.1)',
              borderRadius: '16px',
              padding: 24,
              boxShadow: '0 24px 64px rgba(0, 0, 0, 0.65)'
            }}
            className="animate-fade-in"
          >
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center', justifyContent: 'space-between', marginBottom: 16 }}>
              <div>
                <h3 style={{ margin: 0, fontSize: 18, fontWeight: 700, color: 'var(--text-primary)' }}>
                  Indexing Jobs — {jobsRepo.name}
                </h3>
                <p style={{ margin: '4px 0 0', fontSize: 12, color: 'var(--text-muted)' }}>
                  Live pipeline progress and historical index runs
                </p>
              </div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                {latestJob && isJobActive(latestJob.status) && (
                  <button
                    className="neo-btn"
                    onClick={() => handleCancelJob(latestJob.job_id)}
                    style={{ color: '#fb7185', fontSize: 12, padding: '6px 12px' }}
                  >
                    <Ban style={{ width: 13, height: 13 }} />
                    Cancel Job
                  </button>
                )}
                <button
                  className="neo-btn"
                  onClick={() => handleTriggerReindex(jobsRepo)}
                  disabled={jobsRepo.archive || !!reindexingId || jobsLoading || isJobActive(latestJob?.status)}
                  style={{ color: '#34d399', fontSize: 12, padding: '6px 12px' }}
                >
                  <RefreshCw style={{ width: 13, height: 13 }} />
                  {jobsRepo.archive ? 'Re-upload required' : 'Trigger Run'}
                </button>
                <button onClick={() => { historyRequest.current++; setJobsRepo(null); }} className="icon-btn" aria-label="Close Jobs Modal">
                  <X style={{ width: 16, height: 16 }} />
                </button>
              </div>
            </div>

            {jobError && <p role="alert">{jobError} <button className="neo-btn" onClick={() => openJobsModal(jobsRepo)}>Refresh history</button></p>}
            {jobsLoading ? (
              <p style={{ fontSize: 13, color: 'var(--text-muted)', padding: '24px 0', textAlign: 'center' }}>
                Loading indexing history...
              </p>
            ) : jobError && !jobs.length ? null : jobs.length === 0 ? (
              <p style={{ fontSize: 13, color: 'var(--text-muted)', padding: '24px 0', textAlign: 'center' }}>
                No index jobs recorded yet for this repository. Click &quot;Trigger Run&quot; to start indexing.
              </p>
            ) : (
              <>
                <PipelineProgress stages={buildStagesFromJob(latestJob)} logs={jobLogs} />
                <div style={{ marginTop: 16 }}>
                  <h4 style={{ fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.06em', color: 'var(--text-muted)', marginBottom: 8 }}>
                    Job History ({jobs.length})
                  </h4>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                    {jobs.map((j) => (
                      <div
                        key={j.job_id}
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'space-between',
                          padding: '10px 12px',
                          borderRadius: 'var(--radius-sm)',
                          background: 'rgba(255,255,255,0.03)',
                          border: '1px solid rgba(255,255,255,0.07)',
                          fontSize: 12
                        }}
                      >
                        <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 }}>
                          <span className="badge badge-info">{j.status.toUpperCase()}</span>
                          <span style={{ fontFamily: 'monospace', color: 'var(--text-secondary)' }}>{j.job_id.slice(0, 8)}</span>
                          <span style={{ color: 'var(--text-muted)' }}>
                            {j.progress}% • {j.files_processed || 0} files • {j.symbols_extracted || 0} symbols
                          </span>
                        </div>
                        <span style={{ color: 'var(--text-muted)', fontSize: 11 }}>
                          {j.created_at ? new Date(j.created_at).toLocaleString() : ''}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              </>
            )}
          </div>
        </div>
      )}

      {/* Neumorphic Disconnect Confirmation Modal */}
      {repoToDelete && (
        <div role="dialog" aria-modal="true" aria-label="Disconnect repository"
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
              background: 'var(--bg-secondary)',
              maxHeight: '90dvh',
              overflowY: 'auto',
              overflowWrap: 'anywhere',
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
