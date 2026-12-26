import React, { useState, useEffect } from 'react';
import { GitCommit, Search, ShieldCheck, Play, AlertCircle, Clock } from 'lucide-react';
import useAppStore from '../store/useAppStore';
import { getCommits, GitCommitItem } from '../api/git';
import { searchSymbols, SymbolItem } from '../api/symbols';
import { listAuditEvents, AuditEventItem } from '../api/audit';
import { listRepositories } from '../api/repos';

const CodeIntelView: React.FC = () => {
  const activeRepository = useAppStore((state) => state.activeRepository);
  const setActiveRepository = useAppStore((state) => state.setActiveRepository);
  const setRepositories = useAppStore((state) => state.setRepositories);
  const setSelectedImpactTarget = useAppStore((state) => state.setSelectedImpactTarget);
  const setActiveTab = useAppStore((state) => state.setActiveTab);
  const token = useAppStore((state) => state.token);

  const [subTab, setSubTab] = useState<'symbols' | 'commits' | 'audit'>('symbols');
  const [symbolQuery, setSymbolQuery] = useState('');
  const [symbols, setSymbols] = useState<SymbolItem[]>([]);
  const [symbolsLoading, setSymbolsLoading] = useState(false);

  const [commits, setCommits] = useState<GitCommitItem[]>([]);
  const [commitsLoading, setCommitsLoading] = useState(false);

  const [auditEvents, setAuditEvents] = useState<AuditEventItem[]>([]);
  const [auditLoading, setAuditLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!activeRepository) {
      listRepositories()
        .then((repos) => {
          if (Array.isArray(repos) && repos.length > 0) {
            setRepositories(repos);
            setActiveRepository(repos[0]);
          }
        })
        .catch(() => {});
    }
  }, [activeRepository, setActiveRepository, setRepositories]);

  useEffect(() => {
    if (subTab !== 'symbols' || !activeRepository?.id) return;
    let mounted = true;
    const timer = setTimeout(() => {
      setSymbolsLoading(true);
      setErrorMsg(null);
      searchSymbols(activeRepository.id, symbolQuery.trim())
        .then((res) => {
          if (mounted) setSymbols(Array.isArray(res) ? res : []);
        })
        .catch((err: any) => {
          if (mounted) setErrorMsg(err?.message || 'Failed to search symbols.');
        })
        .finally(() => {
          if (mounted) setSymbolsLoading(false);
        });
    }, 200);
    return () => {
      mounted = false;
      clearTimeout(timer);
    };
  }, [subTab, activeRepository?.id, symbolQuery]);

  useEffect(() => {
    if (subTab !== 'commits' || !activeRepository?.id) return;
    let mounted = true;
    setCommitsLoading(true);
    setErrorMsg(null);
    getCommits(activeRepository.id, 40)
      .then((res) => {
        if (mounted) setCommits(Array.isArray(res) ? res : []);
      })
      .catch((err: any) => {
        if (mounted) setErrorMsg(err?.message || 'Failed to load git commits.');
      })
      .finally(() => {
        if (mounted) setCommitsLoading(false);
      });
    return () => { mounted = false; };
  }, [subTab, activeRepository?.id]);

  useEffect(() => {
    if (subTab !== 'audit' || !token) {
      if (subTab === 'audit') setAuditEvents([]);
      return;
    }
    let mounted = true;
    setAuditLoading(true);
    setErrorMsg(null);
    listAuditEvents({ limit: 50 })
      .then((res) => {
        if (mounted) setAuditEvents(Array.isArray(res) ? res : []);
      })
      .catch((err: any) => {
        if (mounted) setErrorMsg(err?.message || 'Failed to load audit log.');
      })
      .finally(() => {
        if (mounted) setAuditLoading(false);
      });
    return () => { mounted = false; };
  }, [subTab, token]);

  const handleAnalyzeSymbol = (name: string) => {
    setSelectedImpactTarget(name);
    setActiveTab('impact-analysis');
  };

  return (
    <div className="flex flex-col gap-6 animate-fade-in" style={{ width: '100%', maxWidth: 1280, margin: '0 auto' }}>
      <div className="section-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="section-title">Symbols, History & Audit</h1>
          <p style={{ fontSize: 13, color: 'var(--text-tertiary)', marginTop: 4 }}>
            Search indexed AST symbols, browse git commit history, and inspect authenticated audit events
          </p>
        </div>
        <div className="filter-tab-group" style={{ background: 'rgba(0,0,0,0.2)', padding: 4, borderRadius: 'var(--radius-md)' }}>
          <button className={`filter-tab ${subTab === 'symbols' ? 'active' : ''}`} onClick={() => setSubTab('symbols')}>
            <Search style={{ width: 13, height: 13 }} /> Symbols
          </button>
          <button className={`filter-tab ${subTab === 'commits' ? 'active' : ''}`} onClick={() => setSubTab('commits')}>
            <GitCommit style={{ width: 13, height: 13 }} /> Commits
          </button>
          <button className={`filter-tab ${subTab === 'audit' ? 'active' : ''}`} onClick={() => setSubTab('audit')}>
            <ShieldCheck style={{ width: 13, height: 13 }} /> Audit Log
          </button>
        </div>
      </div>

      {errorMsg && (
        <div className="glass-card" style={{ padding: '12px 16px', borderColor: 'rgba(244, 63, 94, 0.35)', color: '#fb7185', fontSize: 13, display: 'flex', alignItems: 'center', gap: 8 }}>
          <AlertCircle style={{ width: 16, height: 16, flexShrink: 0 }} />
          <span>{errorMsg}</span>
        </div>
      )}

      {subTab === 'symbols' && (
        <div className="glass-table-wrap">
          <div style={{ padding: '16px 20px', borderBottom: '1px solid var(--glass-border)', display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12 }}>
            <div style={{ position: 'relative', width: '100%', maxWidth: 420 }}>
              <Search style={{ position: 'absolute', left: 12, top: '50%', transform: 'translateY(-50%)', width: 15, height: 15, color: 'var(--text-tertiary)' }} />
              <input
                type="text"
                placeholder="Search symbols by name (e.g. Service, handler, router)..."
                className="glass-input"
                style={{ width: '100%', paddingLeft: 36, paddingRight: 12, paddingTop: 8, paddingBottom: 8, fontSize: 13 }}
                value={symbolQuery}
                onChange={(e) => setSymbolQuery(e.target.value)}
              />
            </div>
            <span style={{ fontSize: 12, color: 'var(--text-muted)', whiteSpace: 'nowrap' }}>
              {symbolsLoading ? 'Searching...' : `${symbols.length} symbol(s)`}
            </span>
          </div>
          <div style={{ overflowX: 'auto' }}>
            <table className="glass-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Location</th>
                  <th>Type</th>
                  <th>Complexity</th>
                  <th style={{ textAlign: 'right' }}>Action</th>
                </tr>
              </thead>
              <tbody>
                {symbols.length === 0 ? (
                  <tr>
                    <td colSpan={5} style={{ padding: 48, textAlign: 'center', color: 'var(--text-muted)' }}>
                      {symbolsLoading ? 'Searching indexed AST symbols...' : 'No matching symbols found.'}
                    </td>
                  </tr>
                ) : (
                  symbols.map((sym) => (
                    <tr key={sym.id}>
                      <td style={{ fontFamily: 'JetBrains Mono, monospace', fontWeight: 600, color: 'var(--text-primary)' }}>
                        <div>{sym.name}</div>
                        {sym.signature && (
                          <div style={{ fontSize: 11, fontWeight: 400, color: 'var(--text-muted)', marginTop: 2, maxWidth: 320, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={sym.signature}>
                            {sym.signature}
                          </div>
                        )}
                      </td>
                      <td style={{ fontFamily: 'JetBrains Mono, monospace', fontSize: 12, color: 'var(--text-secondary)' }}>
                        {sym.file_path
                          ? `${sym.file_path}${sym.start_line ? `:${sym.start_line}${sym.end_line && sym.end_line !== sym.start_line ? `-${sym.end_line}` : ''}` : ''}`
                          : sym.qualified_name}
                      </td>
                      <td><span className="badge badge-info">{sym.symbol_type}</span></td>
                      <td style={{ fontFamily: 'JetBrains Mono, monospace', fontSize: 12, color: (sym.complexity ?? 0) >= 10 ? '#fbbf24' : 'var(--text-secondary)' }}>
                        {typeof sym.complexity === 'number' ? sym.complexity : '—'}
                      </td>
                      <td style={{ textAlign: 'right' }}>
                        <button
                          className="neo-btn"
                          onClick={() => handleAnalyzeSymbol(sym.qualified_name || sym.name)}
                          style={{ color: '#38bdf8', fontSize: 12, padding: '4px 10px' }}
                        >
                          <Play style={{ width: 11, height: 11 }} />
                          Impact
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {subTab === 'commits' && (
        <div className="glass-table-wrap">
          <div className="glass-table-title">
            <h2>Recent Commits — {activeRepository?.name || 'No Repository'}</h2>
            <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>
              {commitsLoading ? 'Loading...' : `${commits.length} commit(s)`}
            </span>
          </div>
          {commits.length === 0 ? (
            <div style={{ padding: 48, textAlign: 'center', color: 'var(--text-muted)' }}>
              {commitsLoading ? 'Reading git commit history...' : 'No git commit history available for this repository (local .git checkout required).'}
            </div>
          ) : (
            <table className="glass-table">
              <thead>
                <tr>
                  <th>SHA</th>
                  <th>Message</th>
                  <th>Author</th>
                  <th>Diff</th>
                  <th>Timestamp</th>
                </tr>
              </thead>
              <tbody>
                {commits.map((c) => (
                  <tr key={c.sha}>
                    <td style={{ fontFamily: 'JetBrains Mono, monospace', color: '#38bdf8', fontSize: 12 }}>{c.short_sha}</td>
                    <td style={{ color: 'var(--text-primary)', fontSize: 13 }}>
                      <div>{c.message.split('\n')[0]}</div>
                      <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 2 }}>{c.files_changed.length} file(s) changed</div>
                    </td>
                    <td style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{c.author_name}</td>
                    <td style={{ fontFamily: 'JetBrains Mono, monospace', fontSize: 12 }}>
                      <span style={{ color: '#34d399' }}>+{c.insertions}</span>
                      {' '}
                      <span style={{ color: '#fb7185' }}>-{c.deletions}</span>
                    </td>
                    <td style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                      <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                        <Clock style={{ width: 11, height: 11 }} />
                        {new Date(c.timestamp).toLocaleString()}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {subTab === 'audit' && (
        <div className="glass-table-wrap">
          <div className="glass-table-title">
            <h2>Security & Activity Audit Log</h2>
            <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>
              {auditLoading ? 'Loading...' : `${auditEvents.length} event(s)`}
            </span>
          </div>
          {!token ? (
            <div style={{ padding: 48, textAlign: 'center', color: 'var(--text-muted)' }}>
              <p style={{ fontSize: 14, color: 'var(--text-secondary)', marginBottom: 12 }}>Sign in to view your account audit trail.</p>
              <button className="btn-primary" onClick={() => setActiveTab('settings')}>
                Open Account & Settings
              </button>
            </div>
          ) : auditEvents.length === 0 ? (
            <div style={{ padding: 48, textAlign: 'center', color: 'var(--text-muted)' }}>
              {auditLoading ? 'Loading audit events...' : 'No audit events recorded yet.'}
            </div>
          ) : (
            <table className="glass-table">
              <thead>
                <tr>
                  <th>Action</th>
                  <th>Resource</th>
                  <th>Result</th>
                  <th>Timestamp</th>
                </tr>
              </thead>
              <tbody>
                {auditEvents.map((ev) => (
                  <tr key={ev.id}>
                    <td style={{ fontFamily: 'JetBrains Mono, monospace', fontWeight: 600, color: 'var(--text-primary)', fontSize: 12 }}>{ev.action}</td>
                    <td style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                      {ev.resource_type || 'system'}{ev.resource_id ? ` (${ev.resource_id.slice(0, 8)})` : ''}
                    </td>
                    <td>
                      <span className={`badge ${ev.result === 'success' ? 'badge-success' : 'badge-danger'}`}>{ev.result}</span>
                    </td>
                    <td style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                      {ev.created_at ? new Date(ev.created_at).toLocaleString() : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </div>
  );
};

export default CodeIntelView;
