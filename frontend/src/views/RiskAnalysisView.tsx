import React, { useState, useEffect } from 'react';
import RiskFilterBar from '../components/risks/RiskFilterBar';
import StatCard from '../components/common/StatCard';
import ChurnComplexityChart from '../components/risks/ChurnComplexityChart';
import RiskHotspotCard from '../components/risks/RiskHotspotCard';
import useAppStore from '../store/useAppStore';
import { getRisks } from '../api/risks';
import { listRepositories } from '../api/repos';
import { AlertOctagon, RefreshCw, Flame, Download } from 'lucide-react';

const RiskAnalysisView: React.FC = () => {
  const activeRepository = useAppStore((state) => state.activeRepository);
  const setActiveRepository = useAppStore((state) => state.setActiveRepository);
  const setRepositories = useAppStore((state) => state.setRepositories);
  const setRiskCount = useAppStore((state) => state.setRiskCount);

  const [selectedSeverity, setSelectedSeverity] = useState<string>('ALL');
  const [selectedType, setSelectedType] = useState<string>('ALL');
  const [risks, setRisks] = useState<any[]>([]);
  const [totalFindings, setTotalFindings] = useState<string>('0');
  const [godClassesCount, setGodClassesCount] = useState<string>('0');
  const [cyclesCount, setCyclesCount] = useState<string>('0');
  const [subtitle, setSubtitle] = useState<string>('0 Critical, 0 High');

  const handleExportCSV = () => {
    if (risks.length === 0) return;
    const headers = ['Title', 'Severity', 'Finding Type', 'Target Component', 'Explanation', 'Recommendations'];
    const csvLines = [headers.join(',')];

    risks.forEach(r => {
      const escapeCsv = (val: any) => `"${(String(val ?? '')).replace(/"/g, '""')}"`;
      csvLines.push([
        escapeCsv(r.title),
        escapeCsv(r.severity),
        escapeCsv(r.type),
        escapeCsv(r.target),
        escapeCsv(r.explanation),
        escapeCsv((r.recommendations || []).join('; '))
      ].join(','));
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
    let isMounted = true;
    if (!activeRepository?.id) return;

    getRisks(activeRepository.id)
      .then((data: any) => {
        if (isMounted && Array.isArray(data)) {
          const mapped = data.map((r: any) => ({
            id: r.id || String(Math.random()),
            title: r.title || r.description || 'Architectural Risk Detected',
            severity: (r.severity || r.level || 'MEDIUM').toUpperCase(),
            type: r.type || r.finding_type || 'Architectural Risk',
            target: r.target || r.target_name || 'src/',
            explanation: r.explanation || r.description || '',
            evidence: r.evidence || {},
            recommendations: Array.isArray(r.recommendations) ? r.recommendations : [r.recommendation || 'Refactor component']
          }));
          setRisks(mapped);
          setTotalFindings(String(mapped.length));
          setRiskCount(mapped.length);

          const criticals = mapped.filter(m => m.severity === 'CRITICAL').length;
          const highs = mapped.filter(m => m.severity === 'HIGH').length;
          setSubtitle(`${criticals} Critical, ${highs} High`);

          const godCount = mapped.filter(m => String(m.type).toLowerCase().includes('god') || String(m.type).toLowerCase().includes('excessive') || String(m.title).toLowerCase().includes('god')).length;
          const cycleCount = mapped.filter(m => String(m.type).toLowerCase().includes('circular') || String(m.type).toLowerCase().includes('cycle') || String(m.title).toLowerCase().includes('cycle')).length;

          setGodClassesCount(String(godCount));
          setCyclesCount(String(cycleCount));
        }
      })
      .catch(() => {});

    return () => { isMounted = false; };
  }, [activeRepository?.id]);

  const filteredRisks = risks.filter((r) => {
    const normSeverity = (r.severity || '').toLowerCase().replace(/_/g, ' ');
    const normSelSeverity = (selectedSeverity || '').toLowerCase().replace(/_/g, ' ');
    const matchesSeverity = selectedSeverity === 'ALL' || normSeverity === normSelSeverity;

    const normType = (r.type || '').toLowerCase().replace(/_/g, ' ');
    const normSelType = (selectedType || '').toLowerCase().replace(/_/g, ' ');
    const matchesType = selectedType === 'ALL' || normType === normSelType || normType.includes(normSelType);

    return matchesSeverity && matchesType;
  });

  return (
    <div className="flex flex-col gap-6 animate-fade-in" style={{ width: '100%', maxWidth: 1280, margin: '0 auto' }}>
      {/* Header */}
      <div className="section-header">
        <div>
          <h1 className="section-title">Architectural Risk & Health</h1>
          <p style={{ fontSize: 13, color: 'var(--text-tertiary)', marginTop: 4 }}>
            Identify and prioritize high-risk components, God classes, and architectural debt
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

      {/* Filter Bar */}
      <div className="glass-card" style={{ padding: 16, position: 'relative', zIndex: 50 }}>
        <RiskFilterBar
          selectedSeverity={selectedSeverity as any}
          onSeverityChange={(sev) => setSelectedSeverity(sev)}
          selectedType={selectedType}
          onTypeChange={(t) => setSelectedType(t)}
        />
      </div>

      <div className="responsive-grid-12">
        {/* Left Stats Column */}
        <div style={{ gridColumn: 'span 4', display: 'flex', flexDirection: 'column', gap: 16 }}>
          <StatCard 
            title="Total Findings" 
            value={totalFindings} 
            subtitle={subtitle} 
            icon={AlertOctagon} 
            accentColor="red" 
            onClick={() => { setSelectedSeverity('ALL'); setSelectedType('ALL'); }}
          />
          <StatCard 
            title="God Classes" 
            value={godClassesCount} 
            subtitle="Avg lines > 200" 
            icon={Flame} 
            accentColor="yellow" 
            onClick={() => setSelectedType('God Class')}
          />
          <StatCard 
            title="Circular Dependencies" 
            value={cyclesCount} 
            subtitle="SCC cycles detected" 
            icon={RefreshCw} 
            accentColor="indigo" 
            onClick={() => setSelectedType('Circular Dependency')}
          />
        </div>

        {/* Right Churn Chart Column */}
        <div style={{ gridColumn: 'span 8' }}>
          <ChurnComplexityChart 
            data={risks.map(r => ({
              path: r.target || r.title || 'Unknown Component',
              churn: Math.round((r.evidence?.lines || r.score || 50) * 0.8),
              complexity: Math.round(r.score || 45)
            }))}
            onPointClick={(file) => {
              useAppStore.getState().setSelectedImpactTarget(file.path);
              useAppStore.getState().setActiveTab('impact-analysis');
            }}
          />
        </div>
      </div>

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
      </div>
    </div>
  );
};

export default RiskAnalysisView;
