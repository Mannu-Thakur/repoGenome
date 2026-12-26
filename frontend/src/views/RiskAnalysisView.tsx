import React, { useState, useEffect } from 'react';
import RiskFilterBar from '../components/risks/RiskFilterBar';
import StatCard from '../components/common/StatCard';
import ChurnComplexityChart from '../components/risks/ChurnComplexityChart';
import RiskHotspotCard from '../components/risks/RiskHotspotCard';
import useAppStore from '../store/useAppStore';
import { getRisks, getRiskSummary } from '../api/risks';
import { getCycles } from '../api/graph';
import { getHotspots, GitHotspotItem } from '../api/git';
import { listRepositories } from '../api/repos';
import { escapeCsvCell } from '../utils/csv';
import { AlertOctagon, RefreshCw, Flame, Download, GitCommit, AlertCircle, ShieldAlert } from 'lucide-react';

const PAGE_SIZE = 50;

interface DependencyCycle {
  nodes: string[];
  length: number;
  impact: string;
}

const RiskAnalysisView: React.FC = () => {
  const activeRepository = useAppStore((state) => state.activeRepository);
  const setActiveRepository = useAppStore((state) => state.setActiveRepository);
  const setRepositories = useAppStore((state) => state.setRepositories);
  const setRiskCount = useAppStore((state) => state.setRiskCount);

  const [selectedSeverity, setSelectedSeverity] = useState<string>('ALL');
  const [selectedType, setSelectedType] = useState<string>('ALL');
  const [page, setPage] = useState<number>(0);
  const [risks, setRisks] = useState<any[]>([]);
  const [cycles, setCycles] = useState<DependencyCycle[]>([]);
  const [hotspots, setHotspots] = useState<GitHotspotItem[]>([]);
  const [riskScore, setRiskScore] = useState<number>(0);
  const [totalFindingsNum, setTotalFindingsNum] = useState<number>(0);
  const [totalFindings, setTotalFindings] = useState<string>('0');
  const [godClassesCount, setGodClassesCount] = useState<string>('0');
  const [cyclesCount, setCyclesCount] = useState<string>('0');
  const [subtitle, setSubtitle] = useState<string>('0 Critical, 0 High');
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleExportCSV = () => {
    if (risks.length === 0) return;
    const headers = ['Title', 'Severity', 'Finding Type', 'Score', 'Target Component', 'Explanation', 'Recommendations'];
    const csvLines = [headers.join(',')];

    risks.forEach((r) => {
      csvLines.push(
        [
          escapeCsvCell(r.title),
          escapeCsvCell(r.severity),
          escapeCsvCell(r.type),
          escapeCsvCell(r.score ?? 0),
          escapeCsvCell(r.target),
          escapeCsvCell(r.explanation),
          escapeCsvCell((r.recommendations || []).join('; '))
        ].join(',')
      );
    });

    const blob = new Blob([csvLines.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    const cleanRepoName = (activeRepository?.name || 'repo').replace(/[\/\\?%*:|"<>]/g, '_');
    link.setAttribute('download', `risk_hotspots_${cleanRepoName}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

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
    setPage(0);
  }, [activeRepository?.id]);

  useEffect(() => {
    let isMounted = true;
    if (!activeRepository?.id) return;

    setErrorMsg(null);
    const normalizedType =
      selectedType !== 'ALL' ? selectedType.trim().toLowerCase().replace(/\s+/g, '_') : undefined;

    Promise.all([
      getRisks(activeRepository.id, {
        severity: selectedSeverity !== 'ALL' ? selectedSeverity : undefined,
        finding_type: normalizedType,
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
      }),
      getRiskSummary(activeRepository.id).catch(() => null),
      getCycles(activeRepository.id).catch(() => []),
      getHotspots(activeRepository.id).catch(() => [])
    ])
      .then(([riskData, summaryData, cycleData, hotspotData]: any[]) => {
        if (!isMounted) return;

        const mapped = Array.isArray(riskData)
          ? riskData.map((r: any, idx: number) => ({
              id: r.id || `risk-${idx}`,
              title: r.title || r.description || 'Architectural Risk Detected',
              severity: (r.severity || r.level || 'MEDIUM').toUpperCase(),
              type: r.type || r.finding_type || 'Architectural Risk',
              score: typeof r.score === 'number' ? r.score : 0,
              target: r.target || r.target_name || 'src/',
              target_name: r.target_name ?? null,
              graph_node_id: r.graph_node_id ?? null,
              explanation: r.explanation || r.description || '',
              evidence: r.evidence || {},
              recommendations: Array.isArray(r.recommendations)
                ? r.recommendations
                : [r.recommendation || 'Refactor component']
            }))
          : [];

        const safeCycles: DependencyCycle[] = Array.isArray(cycleData) ? cycleData : [];
        const safeHotspots: GitHotspotItem[] = Array.isArray(hotspotData) ? hotspotData : [];

        setRisks(mapped);
        setCycles(safeCycles);
        setHotspots(safeHotspots);

        const summaryTotal = typeof summaryData?.total_findings === 'number' ? summaryData.total_findings : mapped.length;
        const sevMap: Record<string, number> = summaryData?.findings_by_severity || {};
        const criticals = summaryData
          ? (sevMap.critical ?? sevMap.CRITICAL ?? 0)
          : mapped.filter((m) => m.severity === 'CRITICAL').length;
        const highs = summaryData
          ? (sevMap.high ?? sevMap.HIGH ?? 0)
          : mapped.filter((m) => m.severity === 'HIGH').length;
        const weightedScore = typeof summaryData?.risk_score === 'number' ? summaryData.risk_score : 0;

        setRiskScore(weightedScore);
        setTotalFindingsNum(summaryTotal);
        setTotalFindings(String(summaryTotal));
        setRiskCount(summaryTotal);
        setSubtitle(`${criticals} Critical, ${highs} High`);

        const godCount = mapped.filter(
          (m) =>
            String(m.type).toLowerCase().includes('god') ||
            String(m.type).toLowerCase().includes('excessive') ||
            String(m.title).toLowerCase().includes('god')
        ).length;

        setGodClassesCount(String(godCount));
        setCyclesCount(String(safeCycles.length));
      })
      .catch((err: any) => {
        if (isMounted) setErrorMsg(err?.message || 'Failed to load risk analysis data.');
      });

    return () => {
      isMounted = false;
    };
  }, [activeRepository?.id, selectedSeverity, selectedType, page, setRiskCount]);

  const filteredRisks = risks;

  const chartData = risks.map((r) => {
    const targetLower = String(r.target || '').toLowerCase();
    const matchedHotspot = hotspots.find((h) => h.file_path.toLowerCase().endsWith(targetLower) || targetLower.endsWith(h.file_path.toLowerCase()));
    return {
      path: r.target || r.title || 'Unknown Component',
      churn: matchedHotspot ? matchedHotspot.commit_count : 0,
      complexity: Math.round(r.score || r.evidence?.lines || 0)
    };
  });

  return (
    <div className="flex flex-col gap-6 animate-fade-in" style={{ width: '100%', maxWidth: 1280, margin: '0 auto' }}>
      {/* Header */}
      <div className="section-header">
        <div>
          <h1 className="section-title">Architectural Risk & Health</h1>
          <p style={{ fontSize: 13, color: 'var(--text-tertiary)', marginTop: 4 }}>
            Identify and prioritize high-risk components, God classes, circular dependencies, and churn hotspots
          </p>
        </div>
        <button
          className="btn-primary"
          onClick={handleExportCSV}
          disabled={risks.length === 0}
          style={{ opacity: risks.length === 0 ? 0.6 : 1, cursor: risks.length === 0 ? 'not-allowed' : 'pointer' }}
        >
          <Download style={{ width: 14, height: 14 }} />
          Export CSV
        </button>
      </div>

      {errorMsg && (
        <div className="glass-card" style={{ padding: '12px 16px', borderColor: 'rgba(244, 63, 94, 0.35)', color: '#fb7185', fontSize: 13, display: 'flex', alignItems: 'center', gap: 8 }}>
          <AlertCircle style={{ width: 16, height: 16, flexShrink: 0 }} />
          <span>{errorMsg}</span>
        </div>
      )}

      {/* Filter Bar */}
      <div className="glass-card" style={{ padding: 16, position: 'relative', zIndex: 50 }}>
        <RiskFilterBar
          selectedSeverity={selectedSeverity as any}
          onSeverityChange={(sev) => {
            setSelectedSeverity(sev);
            setPage(0);
          }}
          selectedType={selectedType}
          onTypeChange={(t) => {
            setSelectedType(t);
            setPage(0);
          }}
        />
      </div>

      <div className="responsive-grid-12">
        {/* Left Stats Column */}
        <div style={{ gridColumn: 'span 4', display: 'flex', flexDirection: 'column', gap: 16 }}>
          <StatCard
            title="Weighted Risk Score"
            value={`${riskScore}/100`}
            subtitle="Severity-weighted composite"
            icon={ShieldAlert}
            accentColor={riskScore >= 60 ? 'red' : riskScore >= 30 ? 'yellow' : 'indigo'}
          />
          <StatCard
            title="Total Findings"
            value={totalFindings}
            subtitle={subtitle}
            icon={AlertOctagon}
            accentColor="red"
            onClick={() => {
              setSelectedSeverity('ALL');
              setSelectedType('ALL');
              setPage(0);
            }}
          />
          <StatCard
            title="God Classes"
            value={godClassesCount}
            subtitle="Avg lines > 200"
            icon={Flame}
            accentColor="yellow"
            onClick={() => {
              setSelectedType('God Class');
              setPage(0);
            }}
          />
          <StatCard
            title="Circular Dependencies"
            value={cyclesCount}
            subtitle="Graph cycles detected"
            icon={RefreshCw}
            accentColor="indigo"
            onClick={() => {
              setSelectedType('Circular Dependency');
              setPage(0);
            }}
          />
        </div>

        {/* Right Churn Chart Column */}
        <div style={{ gridColumn: 'span 8' }}>
          <ChurnComplexityChart
            data={chartData}
            onPointClick={(file) => {
              useAppStore.getState().setSelectedImpactTarget(file.path);
              useAppStore.getState().setActiveTab('impact-analysis');
            }}
          />
        </div>
      </div>

      {/* Circular Dependencies Section */}
      {cycles.length > 0 && (
        <div className="glass-card" style={{ padding: 20 }}>
          <h2 style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)', margin: '0 0 12px', display: 'flex', alignItems: 'center', gap: 8 }}>
            <RefreshCw style={{ width: 16, height: 16, color: '#818cf8' }} />
            Detected Circular Dependencies ({cycles.length})
          </h2>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {cycles.map((cycle, idx) => (
              <div
                key={idx}
                style={{
                  padding: '10px 14px',
                  borderRadius: 'var(--radius-sm)',
                  background: 'rgba(129, 140, 248, 0.08)',
                  border: '1px solid rgba(129, 140, 248, 0.25)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: 12,
                  flexWrap: 'wrap'
                }}
              >
                <code style={{ fontSize: 12, color: 'var(--text-primary)' }}>
                  {cycle.nodes.join(' → ')} → {cycle.nodes[0]}
                </code>
                <span className="badge badge-info" style={{ fontSize: 10 }}>
                  length {cycle.length}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Git Churn Hotspots Section */}
      {hotspots.length > 0 && (
        <div className="glass-card" style={{ padding: 20 }}>
          <h2 style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)', margin: '0 0 12px', display: 'flex', alignItems: 'center', gap: 8 }}>
            <GitCommit style={{ width: 16, height: 16, color: '#fbbf24' }} />
            Git Churn Hotspots (Last 90 Days)
          </h2>
          <div style={{ overflowX: 'auto' }}>
            <table className="glass-table">
              <thead>
                <tr>
                  <th>File</th>
                  <th>Commits</th>
                  <th>Bug Fixes</th>
                  <th>Authors</th>
                  <th>Primary Author</th>
                </tr>
              </thead>
              <tbody>
                {hotspots.slice(0, 10).map((h) => (
                  <tr key={h.file_path}>
                    <td style={{ fontFamily: 'JetBrains Mono, monospace', fontSize: 12, color: 'var(--text-primary)' }}>{h.file_path}</td>
                    <td>{h.commit_count}</td>
                    <td>{h.bug_fix_commit_count}</td>
                    <td>{h.author_count}</td>
                    <td style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                      {h.primary_author || 'Unknown'} ({h.primary_author_pct}%)
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Hotspots Section */}
      <div>
        <h2 style={{ fontSize: 18, fontWeight: 700, color: 'var(--text-primary)', marginBottom: 16 }}>
          Identified Risk Hotspots ({filteredRisks.length})
        </h2>
        {filteredRisks.length === 0 ? (
          <div className="glass-card" style={{ padding: 48, textAlign: 'center', color: 'var(--text-muted)' }}>
            <p style={{ fontSize: 14, fontWeight: 500 }}>No risk hotspots match the selected filter.</p>
          </div>
        ) : (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(360px, 1fr))', gap: 20 }}>
            {filteredRisks.map((risk) => (
              <RiskHotspotCard key={risk.id} risk={risk} />
            ))}
          </div>
        )}
        {(page > 0 || risks.length === PAGE_SIZE || totalFindingsNum > (page + 1) * PAGE_SIZE) && (
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: 18 }}>
            <button
              className="btn-ghost"
              disabled={page === 0}
              onClick={() => setPage((p) => Math.max(0, p - 1))}
              style={{ fontSize: 12, padding: '6px 14px', opacity: page === 0 ? 0.5 : 1 }}
            >
              Previous
            </button>
            <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>
              Page {page + 1} · Showing {filteredRisks.length} finding(s)
            </span>
            <button
              className="btn-ghost"
              disabled={risks.length < PAGE_SIZE}
              onClick={() => setPage((p) => p + 1)}
              style={{ fontSize: 12, padding: '6px 14px', opacity: risks.length < PAGE_SIZE ? 0.5 : 1 }}
            >
              Next
            </button>
          </div>
        )}
      </div>
    </div>
  );
};

export default RiskAnalysisView;
