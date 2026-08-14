import React, { useState, useEffect } from 'react';
import ImpactAnalyzer from '../components/impact/ImpactAnalyzer';
import ImpactTree, { ImpactNode } from '../components/impact/ImpactTree';
import TestImpactList from '../components/impact/TestImpactList';
import useAppStore from '../store/useAppStore';
import { runImpactAnalysis } from '../api/impact';
import { listRepositories } from '../api/repos';
import { ImpactResult } from '../types/impact';
import { Activity, Layers, Sliders, TestTube2, ShieldAlert, ShieldCheck, Download } from 'lucide-react';

const ImpactAnalysisView: React.FC = () => {
  const activeRepository = useAppStore((state) => state.activeRepository);
  const setActiveRepository = useAppStore((state) => state.setActiveRepository);
  const setRepositories = useAppStore((state) => state.setRepositories);
  const selectedImpactTarget = useAppStore((state) => state.selectedImpactTarget);
  const setSelectedImpactTarget = useAppStore((state) => state.setSelectedImpactTarget);

  const [analysisResult, setAnalysisResult] = useState<ImpactResult | null>(null);
  const [isAnalyzing, setIsAnalyzing] = useState<boolean>(false);
  const [hasAnalyzed, setHasAnalyzed] = useState<boolean>(false);
  const [targetSymbol, setTargetSymbol] = useState<string>('');
  const [depthHops, setDepthHops] = useState<number>(3);

  const handleExportCSV = () => {
    if (affectedComponents.length === 0 && affectedTests.length === 0) return;
    const headers = ['Category', 'Name/ID', 'Type/Severity', 'Depth Hops', 'FilePath / Description'];
    const csvLines = [headers.join(',')];

    const escapeCsv = (val: string) => `"${(val || '').replace(/"/g, '""')}"`;

    affectedComponents.forEach((comp: any) => {
      csvLines.push([
        escapeCsv('Affected Component'),
        escapeCsv(comp.name || comp.id),
        escapeCsv(comp.type || 'Symbol'),
        escapeCsv(String(comp.depth ?? 1)),
        escapeCsv(comp.filePath || '')
      ].join(','));
    });

    affectedTests.forEach((t: any) => {
      csvLines.push([
        escapeCsv('Affected Test'),
        escapeCsv(t.name || t.test_file || t.id),
        escapeCsv(t.status || t.severity || 'TEST'),
        escapeCsv(String(t.depth ?? 1)),
        escapeCsv(t.file || t.test_file || '')
      ].join(','));
    });

    const blob = new Blob([csvLines.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    const cleanTarget = (targetSymbol || activeRepository?.name || 'impact').replace(/[\/\\?%*:|"<>]/g, '_');
    link.setAttribute('download', `impact_blast_radius_${cleanTarget}.csv`);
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

  const handleAnalyze = async (target: string, depth: number) => {
    if (!activeRepository?.id) return;
    const queryTarget = target || selectedImpactTarget || '';
    if (!queryTarget.trim()) return;

    setIsAnalyzing(true);
    setTargetSymbol(queryTarget);
    setDepthHops(depth);

    try {
      const res: any = await runImpactAnalysis(activeRepository.id, {
        target: queryTarget,
        symbol: queryTarget,
        depth: depth
      });

      if (res) {
        setAnalysisResult(res);
        setHasAnalyzed(true);
      }
    } catch {
      // Create clean empty result on failure
      setAnalysisResult({
        target: queryTarget,
        score: 0,
        risk_level: 'NONE',
        affected_components: [],
        affected_tests: [],
        found_target: false,
        summary: `Error analyzing blast radius for '${queryTarget}'.`
      });
      setHasAnalyzed(true);
    } finally {
      setIsAnalyzing(false);
    }
  };

  // Run initial analysis if target is pre-selected
  useEffect(() => {
    if (activeRepository?.id && selectedImpactTarget && !hasAnalyzed) {
      handleAnalyze(selectedImpactTarget, 3);
    }
  }, [activeRepository?.id, selectedImpactTarget]);

  const handleSelectSample = (st: string) => {
    setSelectedImpactTarget(st);
    handleAnalyze(st, depthHops);
  };

  const affectedComponents: ImpactNode[] = (analysisResult?.affected_components as any) || (analysisResult?.affectedComponents as any) || [];
  const affectedTests = (analysisResult?.affected_tests as any) || (analysisResult?.testImpact as any) || [];
  const scoreVal = typeof analysisResult?.score === 'number'
    ? (analysisResult.score <= 1 && analysisResult.score > 0 ? Math.round(analysisResult.score * 100) : Math.round(analysisResult.score))
    : 0;

  // Risk theme calculation
  const getRiskTheme = () => {
    if (!hasAnalyzed) return { color: '#64748b', bg: 'rgba(100, 116, 139, 0.12)', border: 'rgba(100, 116, 139, 0.25)', label: 'IDLE / READY' };
    const risk = analysisResult?.risk_level || (scoreVal === 0 ? 'NONE' : scoreVal <= 30 ? 'LOW' : scoreVal <= 65 ? 'MODERATE' : scoreVal <= 85 ? 'HIGH' : 'CRITICAL');
    switch (risk) {
      case 'LOW': return { color: '#34d399', bg: 'rgba(52, 211, 153, 0.14)', border: 'rgba(52, 211, 153, 0.3)', label: 'LOW IMPACT' };
      case 'MODERATE': return { color: '#fbbf24', bg: 'rgba(251, 191, 36, 0.14)', border: 'rgba(251, 191, 36, 0.3)', label: 'MODERATE IMPACT' };
      case 'HIGH': return { color: '#fb7185', bg: 'rgba(251, 113, 133, 0.14)', border: 'rgba(251, 113, 133, 0.3)', label: 'HIGH BLAST RADIUS' };
      case 'CRITICAL': return { color: '#f43f5e', bg: 'rgba(244, 63, 94, 0.18)', border: 'rgba(244, 63, 94, 0.4)', label: 'CRITICAL BLAST RADIUS' };
      default: return { color: '#64748b', bg: 'rgba(100, 116, 139, 0.12)', border: 'rgba(100, 116, 139, 0.25)', label: 'IDLE / READY' };
    }
  };
  const riskTheme = getRiskTheme();

  return (
    <div className="flex flex-col gap-5 animate-fade-in" style={{ width: '100%', maxWidth: 1280, margin: '0 auto' }}>
      {/* Sleek Page Header */}
      <div className="section-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="section-title" style={{ fontSize: 22, letterSpacing: '-0.02em' }}>Change Impact Analysis</h1>
          <p style={{ fontSize: 13, color: 'var(--text-tertiary)', marginTop: 2, margin: 0 }}>
            Compute precise blast radius, affected service dependencies, and regression test suites across the repository graph
          </p>
        </div>
        {hasAnalyzed && (
          <button 
            className="btn-primary" 
            onClick={handleExportCSV}
            disabled={affectedComponents.length === 0 && affectedTests.length === 0}
            style={{ 
              opacity: (affectedComponents.length === 0 && affectedTests.length === 0) ? 0.6 : 1, 
              cursor: (affectedComponents.length === 0 && affectedTests.length === 0) ? 'not-allowed' : 'pointer' 
            }}
          >
            <Download style={{ width: 14, height: 14 }} />
            Export CSV
          </button>
        )}
      </div>

      {/* 1. Hero Control Deck Card */}
      <div className="neo-card" style={{ padding: '18px 22px' }}>
        <ImpactAnalyzer onAnalyze={handleAnalyze} isAnalyzing={isAnalyzing} />
      </div>

      {/* 2. Executive Key Metrics Summary Row (4 Stat Cards) */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 16 }}>
        {/* Metric 1: Blast Radius Score */}
        <div className="neo-card" style={{ padding: '16px 20px', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: 'var(--text-tertiary)', fontSize: 12, marginBottom: 4 }}>
              <Activity style={{ width: 14, height: 14, color: riskTheme.color }} />
              <span style={{ fontWeight: 600 }}>Blast Radius</span>
            </div>
            <div style={{ fontSize: 24, fontWeight: 800, color: 'var(--text-primary)', lineHeight: 1 }}>
              {hasAnalyzed ? `${scoreVal}%` : '0%'}
            </div>
          </div>
          <span style={{ fontSize: 10, fontWeight: 700, padding: '4px 10px', borderRadius: 'var(--radius-full)', background: riskTheme.bg, border: `1px solid ${riskTheme.border}`, color: riskTheme.color, textTransform: 'uppercase', letterSpacing: '0.04em' }}>
            {riskTheme.label}
          </span>
        </div>

        {/* Metric 2: Affected Graph Nodes */}
        <div className="neo-card" style={{ padding: '16px 20px', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: 'var(--text-tertiary)', fontSize: 12, marginBottom: 4 }}>
              <Layers style={{ width: 14, height: 14, color: 'var(--accent)' }} />
              <span style={{ fontWeight: 600 }}>Affected Nodes</span>
            </div>
            <div style={{ fontSize: 24, fontWeight: 800, color: 'var(--text-primary)', lineHeight: 1 }}>
              {hasAnalyzed ? affectedComponents.length : '0'}
            </div>
          </div>
          <span style={{ fontSize: 11, fontWeight: 600, color: 'var(--accent)', background: 'var(--accent-subtle)', padding: '3px 8px', borderRadius: 6 }}>
            {hasAnalyzed ? `${affectedComponents.length} symbols` : 'Ready'}
          </span>
        </div>

        {/* Metric 3: Max Propagation Depth */}
        <div className="neo-card" style={{ padding: '16px 20px', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: 'var(--text-tertiary)', fontSize: 12, marginBottom: 4 }}>
              <Sliders style={{ width: 14, height: 14, color: '#c084fc' }} />
              <span style={{ fontWeight: 600 }}>Max Depth</span>
            </div>
            <div style={{ fontSize: 24, fontWeight: 800, color: 'var(--text-primary)', lineHeight: 1 }}>
              {depthHops} <span style={{ fontSize: 14, fontWeight: 600, color: 'var(--text-tertiary)' }}>Hops</span>
            </div>
          </div>
          <span style={{ fontSize: 11, fontWeight: 600, color: '#c084fc', background: 'rgba(192, 132, 252, 0.12)', padding: '3px 8px', borderRadius: 6 }}>
            Transitive
          </span>
        </div>

        {/* Metric 4: Impacted Test Suites */}
        <div className="neo-card" style={{ padding: '16px 20px', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: 'var(--text-tertiary)', fontSize: 12, marginBottom: 4 }}>
              <TestTube2 style={{ width: 14, height: 14, color: '#34d399' }} />
              <span style={{ fontWeight: 600 }}>Impacted Tests</span>
            </div>
            <div style={{ fontSize: 24, fontWeight: 800, color: 'var(--text-primary)', lineHeight: 1 }}>
              {hasAnalyzed ? affectedTests.length : '0'}
            </div>
          </div>
          <span style={{ fontSize: 11, fontWeight: 600, color: '#34d399', background: 'rgba(52, 211, 153, 0.12)', padding: '3px 8px', borderRadius: 6 }}>
            Pytest Suite
          </span>
        </div>
      </div>

      {/* 3. Main Workspace Split: Left (ImpactTree 7 cols) & Right (Test Suite & Narrative 5 cols) */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(12, 1fr)', gap: 20, alignItems: 'stretch' }}>
        {/* Left Column: Affected Graph Components (Tree View) */}
        <div style={{ gridColumn: 'span 7' }}>
          <div className="neo-card" style={{ padding: 22, height: '100%', minHeight: 460 }}>
            <ImpactTree
              data={affectedComponents}
              targetSymbol={targetSymbol || selectedImpactTarget || ''}
              hasAnalyzed={hasAnalyzed}
              isAnalyzing={isAnalyzing}
              onSelectSample={handleSelectSample}
            />
          </div>
        </div>

        {/* Right Column: Impacted Test Suite & Risk Context */}
        <div style={{ gridColumn: 'span 5', display: 'flex', flexDirection: 'column', gap: 20 }}>
          {/* Risk Narrative Banner */}
          <div
            className="neo-card"
            style={{
              padding: '16px 18px',
              borderColor: riskTheme.border,
              background: riskTheme.bg,
              display: 'flex',
              alignItems: 'flex-start',
              gap: 12
            }}
          >
            {analysisResult?.risk_level === 'CRITICAL' || analysisResult?.risk_level === 'HIGH' ? (
              <ShieldAlert style={{ width: 20, height: 20, color: riskTheme.color, flexShrink: 0, marginTop: 2 }} />
            ) : (
              <ShieldCheck style={{ width: 20, height: 20, color: riskTheme.color, flexShrink: 0, marginTop: 2 }} />
            )}
            <div style={{ lineHeight: 1.45 }}>
              <div style={{ fontSize: 13, fontWeight: 700, color: 'var(--text-primary)', marginBottom: 2 }}>
                {!hasAnalyzed ? 'Graph Workspace Idle' : `Blast Radius Narrative: ${riskTheme.label}`}
              </div>
              <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                {!hasAnalyzed ? (
                  <span>Select a symbol or endpoint route in the control deck above to compute dependency blast radius.</span>
                ) : (
                  analysisResult?.summary || <span>Modifying <strong>{targetSymbol}</strong> has a <strong>{riskTheme.label}</strong> impacting {affectedComponents.length} downstream components.</span>
                )}
              </div>
            </div>
          </div>

          {/* Test Suite Card */}
          <div className="neo-card" style={{ padding: 22, flex: 1, minHeight: 360 }}>
            <TestImpactList tests={affectedTests} hasAnalyzed={hasAnalyzed} />
          </div>
        </div>
      </div>
    </div>
  );
};

export default ImpactAnalysisView;

