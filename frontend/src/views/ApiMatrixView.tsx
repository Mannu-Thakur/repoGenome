import React, { useState, useEffect } from 'react';
import { Search, Download, Database, Server, Zap } from 'lucide-react';
import useAppStore from '../store/useAppStore';
import { getDependencies } from '../api/graph';
import { listRepositories } from '../api/repos';

const ApiMatrixView: React.FC = () => {
  const [searchTerm, setSearchTerm] = useState('');
  const activeRepository = useAppStore((state) => state.activeRepository);
  const setActiveRepository = useAppStore((state) => state.setActiveRepository);
  const setRepositories = useAppStore((state) => state.setRepositories);

  const [rows, setRows] = useState<any[]>([]);
  const [loading, setLoading] = useState<boolean>(true);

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
    let isMounted = true;
    if (!activeRepository?.id) return;
    
    setLoading(true);
    getDependencies(activeRepository.id)
      .then((data: any) => {
        if (isMounted && Array.isArray(data)) {
          const mapped = data.map((d: any) => ({
            method: d.method || 'GET',
            path: d.path || d.target || '/api/v1/resource',
            handler: d.handler || d.symbol || 'Handler.process',
            services: Array.isArray(d.services) ? d.services : [],
            tables: Array.isArray(d.tables) ? d.tables : [],
            events: Array.isArray(d.events) ? d.events : []
          }));
          setRows(mapped);
        }
      })
      .catch(() => {})
      .finally(() => {
        if (isMounted) setLoading(false);
      });

    return () => { isMounted = false; };
  }, [activeRepository?.id]);

  const filteredRows = rows.filter((row) => {
    if (!searchTerm) return true;
    const q = searchTerm.toLowerCase();
    const pathStr = (row.path || '').toLowerCase();
    const handlerStr = (row.handler || '').toLowerCase();
    const servicesArr = Array.isArray(row.services) ? row.services : [];
    const tablesArr = Array.isArray(row.tables) ? row.tables : [];
    return (
      pathStr.includes(q) ||
      handlerStr.includes(q) ||
      servicesArr.some((s: string) => (s || '').toLowerCase().includes(q)) ||
      tablesArr.some((t: string) => (t || '').toLowerCase().includes(q))
    );
  });

  const handleExportCSV = () => {
    if (filteredRows.length === 0) return;
    const headers = ['Method', 'Endpoint Path', 'Handler Symbol', 'Services Called', 'Database Tables', 'Event Channels'];
    const csvLines = [headers.join(',')];

    filteredRows.forEach(row => {
      const escapeCsv = (val: any) => `"${(String(val ?? '')).replace(/"/g, '""')}"`;
      csvLines.push([
        escapeCsv(row.method),
        escapeCsv(row.path),
        escapeCsv(row.handler),
        escapeCsv((row.services || []).join('; ')),
        escapeCsv((row.tables || []).join('; ')),
        escapeCsv((row.events || []).join('; '))
      ].join(','));
    });

    const blob = new Blob([csvLines.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    const cleanRepoName = (activeRepository?.name || 'repo').replace(/[\/\\?%*:|"<>]/g, '_');
    link.setAttribute('download', `api_dependency_matrix_${cleanRepoName}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

  const getMethodBadgeClass = (method: string) => {
    switch (method.toUpperCase()) {
      case 'GET': return 'badge-info';
      case 'POST': return 'badge-success';
      case 'PUT': return 'badge-warning';
      case 'DELETE': return 'badge-danger';
      default: return 'badge-info';
    }
  };

  return (
    <div className="flex flex-col gap-6 animate-fade-in" style={{ width: '100%', maxWidth: 1280, margin: '0 auto', height: '100%', overflowY: 'auto', paddingRight: 4 }}>
      {/* Header */}
      <div className="section-header">
        <div>
          <h1 className="section-title">API & Database Dependency Matrix</h1>
          <p style={{ fontSize: 13, color: 'var(--text-tertiary)', marginTop: 4 }}>
            End-to-end mapping from REST endpoints to services, database tables, and message events
          </p>
        </div>
        <div style={{ display: 'flex', gap: 10 }}>
          <button className="btn-primary" onClick={handleExportCSV}>
            <Download style={{ width: 14, height: 14 }} />
            Export CSV
          </button>
        </div>
      </div>

      {/* Main Glass Table Container */}
      <div className="glass-table-wrap">
        {/* Search Bar */}
        <div style={{
          padding: '16px 20px',
          borderBottom: '1px solid var(--glass-border)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          background: 'rgba(8, 12, 24, 0.4)'
        }}>
          <div style={{ position: 'relative', width: 380 }}>
            <Search style={{
              position: 'absolute',
              left: 12,
              top: '50%',
              transform: 'translateY(-50%)',
              width: 16,
              height: 16,
              color: 'var(--text-tertiary)'
            }} />
            <input
              type="text"
              placeholder="Search by endpoint path, handler, service, or table..."
              className="glass-input"
              style={{ width: '100%', paddingLeft: 38, paddingRight: 14, paddingTop: 8, paddingBottom: 8, fontSize: 13 }}
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
            />
          </div>
          <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
            Showing {filteredRows.length} endpoints
          </div>
        </div>

        {/* Table */}
        <div style={{ overflowX: 'auto' }}>
          <table className="glass-table">
            <thead>
              <tr>
                <th>Method</th>
                <th>Endpoint Path</th>
                <th>Handler Symbol</th>
                <th>Services Called</th>
                <th>Database Tables</th>
                <th>Event Channels</th>
              </tr>
            </thead>
            <tbody>
              {filteredRows.length === 0 ? (
                <tr>
                  <td colSpan={6} style={{ padding: 48, textAlign: 'center', color: 'var(--text-muted)' }}>
                    {loading ? 'Analyzing API dependency matrix...' : 'No matching API or database dependencies mapped.'}
                  </td>
                </tr>
              ) : (
                filteredRows.map((row, idx) => (
                  <tr key={idx}>
                    <td>
                      <span className={`badge ${getMethodBadgeClass(row.method)}`}>
                        {row.method}
                      </span>
                    </td>
                    <td>
                      <span style={{ fontFamily: 'JetBrains Mono, monospace', fontSize: 13, fontWeight: 500, color: 'var(--text-primary)' }}>
                        {row.path}
                      </span>
                    </td>
                    <td>
                      <button
                        onClick={() => {
                          useAppStore.getState().setSelectedImpactTarget(row.handler);
                          useAppStore.getState().setActiveTab('impact-analysis');
                        }}
                        style={{ background: 'none', border: 'none', cursor: 'pointer', textAlign: 'left', padding: 0 }}
                        title="Calculate Impact for Handler"
                      >
                        <span style={{ fontFamily: 'JetBrains Mono, monospace', fontSize: 12, color: 'var(--accent-hover)', textDecoration: 'underline' }}>
                          {row.handler}
                        </span>
                      </button>
                    </td>
                    <td>
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                        {row.services.map((s: string) => (
                          <button
                            key={s}
                            onClick={() => setSearchTerm(s)}
                            style={{
                              fontSize: 11,
                              padding: '3px 8px',
                              borderRadius: 'var(--radius-sm)',
                              background: 'var(--glass-bg)',
                              border: '1px solid var(--glass-border)',
                              color: 'var(--text-secondary)',
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: 4,
                              cursor: 'pointer'
                            }}
                            title={`Filter matrix by ${s}`}
                          >
                            <Server style={{ width: 10, height: 10, opacity: 0.7 }} />
                            {s}
                          </button>
                        ))}
                      </div>
                    </td>
                    <td>
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                        {row.tables.map((t: string) => (
                          <button
                            key={t}
                            onClick={() => setSearchTerm(t)}
                            style={{
                              fontSize: 11,
                              padding: '3px 8px',
                              borderRadius: 'var(--radius-sm)',
                              background: 'rgba(168, 85, 247, 0.1)',
                              border: '1px solid rgba(168, 85, 247, 0.2)',
                              color: '#c084fc',
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: 4,
                              cursor: 'pointer'
                            }}
                            title={`Filter matrix by database table ${t}`}
                          >
                            <Database style={{ width: 10, height: 10, opacity: 0.7 }} />
                            {t}
                          </button>
                        ))}
                      </div>
                    </td>
                    <td>
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                        {row.events && row.events.length > 0 ? row.events.map((e: string) => (
                          <button
                            key={e}
                            onClick={() => setSearchTerm(e)}
                            style={{
                              fontSize: 11,
                              padding: '3px 8px',
                              borderRadius: 'var(--radius-sm)',
                              background: 'rgba(249, 115, 22, 0.1)',
                              border: '1px solid rgba(249, 115, 22, 0.2)',
                              color: '#fb923c',
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: 4,
                              cursor: 'pointer'
                            }}
                            title={`Filter matrix by event channel ${e}`}
                          >
                            <Zap style={{ width: 10, height: 10, opacity: 0.7 }} />
                            {e}
                          </button>
                        )) : (
                          <span style={{ fontSize: 11, color: 'var(--text-muted)', fontStyle: 'italic' }}>None</span>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

export default ApiMatrixView;
