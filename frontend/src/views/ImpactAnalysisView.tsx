import React, { useState, useEffect } from 'react';
import { searchSymbols } from '../api/symbols';
import ImpactAnalyzer from '../components/impact/ImpactAnalyzer';
import ImpactTree, { ImpactNode } from '../components/impact/ImpactTree';
import TestImpactList from '../components/impact/TestImpactList';
import useAppStore from '../store/useAppStore';
import { runImpactAnalysis } from '../api/impact';
import { escapeCsvCell } from '../utils/csv';
import { ImpactResult } from '../types/impact';
import { Activity, Layers, Sliders, TestTube2, ShieldAlert, ShieldCheck, Download } from 'lucide-react';

const ImpactAnalysisView: React.FC = () => {
  const activeRepository = useAppStore((state) => state.activeRepository);
  const selectedImpactTarget = useAppStore((state) => state.selectedImpactTarget);
  const setSelectedImpactTarget = useAppStore((state) => state.setSelectedImpactTarget);

  const [analysisResult, setAnalysisResult] = useState<ImpactResult | null>(null);
  const [isAnalyzing, setIsAnalyzing] = useState<boolean>(false);
  const [hasAnalyzed, setHasAnalyzed] = useState<boolean>(false);
  const [targetSymbol, setTargetSymbol] = useState<string>('');
  const [depthHops, setDepthHops] = useState<number>(3);

  const requestId = React.useRef(0);
  const [error, setError] = useState('');
  const [sampleTargets, setSampleTargets] = useState<string[]>([]);

  useEffect(() => {
    let current = true;
    setSampleTargets([]);
    setAnalysisResult(null);
    setHasAnalyzed(false);
    setIsAnalyzing(false);
    setError('');
    if (activeRepository?.id) {
      searchSymbols(activeRepository.id).then(items => {
        const names = items.map(item => item.qualified_name || item.name).filter(name => name && name.length <= 500);
        if (current) setSampleTargets([...new Set(names)].slice(0, 5));
      }).catch(() => {});
    }
    return () => { current = false; requestId.current++; };
  }, [activeRepository?.id]);

  const handleExportCSV = () => {
    if (affectedComponents.length === 0 && affectedTests.length === 0) return;
    const headers = ['Category', 'Name/ID', 'Type/Severity', 'Depth Hops', 'FilePath / Description'];
    const csvLines = [headers.join(',')];

    affectedComponents.forEach((comp: any) => {
      csvLines.push([
        escapeCsvCell('Affected Component'),
        escapeCsvCell(comp.name || comp.id),
        escapeCsvCell(comp.type || 'Symbol'),
        escapeCsvCell(String(comp.depth ?? 1)),
        escapeCsvCell(comp.filePath || comp.path || '')
      ].join(','));
    });

    affectedTests.forEach((t: any) => {
      csvLines.push([
        escapeCsvCell('Affected Test'),
        escapeCsvCell(t.testName || t.test_name || t.name || t.id),
        escapeCsvCell(t.status || t.severity || t.reason || 'TEST'),
        escapeCsvCell(String(t.depth ?? 1)),
        escapeCsvCell(t.testPath || t.test_path || t.file || t.test_file || '')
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


  const handleAnalyze = async (target: string, depth: number) => {
    if (!activeRepository?.id) return;
    const queryTarget = target || selectedImpactTarget || '';
    if (!queryTarget.trim()) return;

    const request = ++requestId.current;
    setError('');
    setAnalysisResult(null);
    setHasAnalyzed(false);
    setIsAnalyzing(true);
    setTargetSymbol(queryTarget);
    setDepthHops(depth);

    try {
      const res: any = await runImpactAnalysis(activeRepository.id, {
        target: queryTarget,
        symbol: queryTarget,
        depth: depth
      });

      if (request !== requestId.current) return;
      if (!res) throw new Error('Empty response');
      setAnalysisResult(res);
      setHasAnalyzed(true);
    } catch {
      if (request === requestId.current) setError('Impact analysis failed. Please retry.');
    } finally {
      if (request === requestId.current) setIsAnalyzing(false);
    }
  };

  // Run initial or target-changed analysis
  useEffect(() => {
    if (activeRepository?.id && selectedImpactTarget && selectedImpactTarget !== targetSymbol) {
      handleAnalyze(selectedImpactTarget, 3);
    }
  }, [activeRepository?.id, selectedImpactTarget]);

  const handleSelectSample = (st: string) => {
    setSelectedImpactTarget(st);
    handleAnalyze(st, depthHops);
  };

  const affectedComponents: ImpactNode[] = (analysisResult?.affected_components as any) || (analysisResult?.affectedComponents as any) || [];
  const affectedCount = analysisResult?.affected_symbols_count ?? affectedComponents.length;
  const affectedTests = (analysisResult?.affected_tests as any) || (analysisResult?.testImpact as any) || [];
  const scoreVal = typeof (analysisResult as any)?.score_percentage === 'number'
    ? Math.round((analysisResult as any).score_percentage)
    : (typeof analysisResult?.score === 'number'
        ? (analysisResult.score <= 1.0 && analysisResult.score > 0 ? Math.round(analysisResult.score * 100) : Math.round(analysisResult.score))
        : 0);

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
          <h1 className="section-title" style={{ fontSize: 22, letterSpacing: '-0.02em', margin: '0 0 4px 0' }}>Change Impact Analysis</h1>
          <p style={{ fontSize: 13, color: 'var(--text-tertiary)', marginTop: 2, margin: 0 }}>
            Compute precise blast radius, affected service dependencies, and regression test suites across the repository graph
          </p>
        </div>
        {hasAnalyzed && (
          <button 
            className="prize-btn" 
            onClick={handleExportCSV}
            disabled={affectedComponents.length === 0 && affectedTests.length === 0}
            style={{ 
              opacity: (affectedComponents.length === 0 && affectedTests.length === 0) ? 0.6 : 1, 
              cursor: (affectedComponents.length === 0 && affectedTests.length === 0) ? 'not-allowed' : 'pointer' 
            }}
          >
            <Download style={{ width: 14, height: 14 }} />
            Export visible CSV
          </button>
        )}
      </div>

      {/* 1. Hero Control Deck Card */}
      <div className="prize-glass-panel" style={{ padding: '22px 26px' }}>
        {error && <p role="alert">{error}</p>}
        <ImpactAnalyzer sampleTargets={sampleTargets} onAnalyze={handleAnalyze} isAnalyzing={isAnalyzing} />
      </div>

      {/* 2. Executive Key Metrics Summary Row (4 Stat Cards) */}
      <div className="stats-grid" style={{ gap: 18, marginBottom: 0 }}>
        {/* Metric 1: Blast Radius Score */}
        <div className="prize-glass-panel" style={{ padding: '18px 22px', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: 'var(--text-tertiary)', fontSize: 12, marginBottom: 6 }}>
              <Activity style={{ width: 15, height: 15, color: riskTheme.color }} />
              <span style={{ fontWeight: 600 }}>Blast Radius</span>
            </div>
            <div style={{ fontSize: 26, fontWeight: 800, color: 'var(--text-primary)', lineHeight: 1 }}>
              {hasAnalyzed ? `${scoreVal}%` : '0%'}
            </div>
          </div>
          <span className="prize-badge" style={{ textTransform: 'uppercase', color: riskTheme.color, borderColor: riskTheme.border }}>
            {riskTheme.label}
          </span>
        </div>

        {/* Metric 2: Affected Graph Nodes */}
        <div className="prize-glass-panel" style={{ padding: '18px 22px', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: 'var(--text-tertiary)', fontSize: 12, marginBottom: 6 }}>
              <Layers style={{ width: 15, height: 15, color: 'rgba(255, 255, 255, 0.85)' }} />
              <span style={{ fontWeight: 600 }}>Affected Nodes</span>
            </div>
            <div style={{ fontSize: 26, fontWeight: 800, color: 'var(--text-primary)', lineHeight: 1 }}>
              {hasAnalyzed ? affectedCount : '0'}
            </div>
          </div>
          <span className="prize-badge">
            {hasAnalyzed ? `${affectedCount} symbols` : 'Ready'}
          </span>
        </div>

        {/* Metric 3: Max Propagation Depth */}
        <div className="prize-glass-panel" style={{ padding: '18px 22px', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: 'var(--text-tertiary)', fontSize: 12, marginBottom: 6 }}>
              <Sliders style={{ width: 15, height: 15, color: 'rgba(255, 255, 255, 0.85)' }} />
              <span style={{ fontWeight: 600 }}>Max Depth</span>
            </div>
            <div style={{ fontSize: 26, fontWeight: 800, color: 'var(--text-primary)', lineHeight: 1 }}>
              {depthHops} <span style={{ fontSize: 14, fontWeight: 600, color: 'var(--text-tertiary)' }}>Hops</span>
            </div>
          </div>
          <span className="prize-badge">
            Transitive
          </span>
        </div>

        {/* Metric 4: Impacted Test Suites */}
        <div className="prize-glass-panel" style={{ padding: '18px 22px', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: 'var(--text-tertiary)', fontSize: 12, marginBottom: 6 }}>
              <TestTube2 style={{ width: 15, height: 15, color: 'rgba(255, 255, 255, 0.85)' }} />
              <span style={{ fontWeight: 600 }}>Impacted Tests</span>
            </div>
            <div style={{ fontSize: 26, fontWeight: 800, color: 'var(--text-primary)', lineHeight: 1 }}>
              {hasAnalyzed ? affectedTests.length : '0'}
            </div>
          </div>
          <span className="prize-badge">
            Test Suite
          </span>
        </div>
      </div>

      {/* 3. Main Workspace Split: Left (ImpactTree 7 cols) & Right (Test Suite & Narrative 5 cols) */}
      <div className="responsive-grid-12" style={{ marginBottom: 0, gap: 20, alignItems: 'stretch' }}>
        {/* Left Column: Affected Graph Components (Tree View) */}
        <div style={{ gridColumn: 'span 7' }}>
          <div className="prize-glass-panel" style={{ padding: 24, height: '100%', minHeight: 460 }}>
            <ImpactTree
              sampleTargets={sampleTargets}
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
            className="prize-glass-panel"
            style={{
              padding: '18px 20px',
              borderColor: riskTheme.border,
              display: 'flex',
              alignItems: 'flex-start',
              gap: 14
            }}
          >
            {analysisResult?.risk_level === 'CRITICAL' || analysisResult?.risk_level === 'HIGH' ? (
              <ShieldAlert style={{ width: 22, height: 22, color: riskTheme.color, flexShrink: 0, marginTop: 2 }} />
            ) : (
              <ShieldCheck style={{ width: 22, height: 22, color: riskTheme.color, flexShrink: 0, marginTop: 2 }} />
            )}
            <div style={{ lineHeight: 1.45 }}>
              <div style={{ fontSize: 13, fontWeight: 700, color: 'var(--text-primary)', marginBottom: 3 }}>
                {!hasAnalyzed ? 'Graph Workspace Idle' : `Blast Radius Narrative: ${riskTheme.label}`}
              </div>
              <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                {!hasAnalyzed ? (
                  <span>Select a symbol or endpoint route in the control deck above to compute dependency blast radius.</span>
                ) : (
                  analysisResult?.summary || (<span>Modifying <strong>{targetSymbol}</strong> has a <strong>{riskTheme.label}</strong> impacting {affectedCount} downstream components.</span>)
                )}
              </div>
            </div>
          </div>

          {/* Test Suite Card */}
          <div className="prize-glass-panel" style={{ padding: 24, flex: 1, minHeight: 360 }}>
            <TestImpactList tests={affectedTests} hasAnalyzed={hasAnalyzed} />
          </div>
        </div>
      </div>
    </div>
  );
};

export default ImpactAnalysisView;

