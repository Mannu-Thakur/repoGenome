import React, { useState, useEffect, useRef } from 'react';
import { 
  BookOpen, X, Code2, Network, Cpu, Copy, Check, 
  Activity, Database, Server, RefreshCw, Play, CheckCircle2, 
  AlertCircle, Send, Radio, Info, ShieldCheck, Terminal
} from 'lucide-react';
import { useAppStore } from '../../store/useAppStore';

interface DocsModalProps {
  isOpen: boolean;
  onClose: () => void;
}

interface TelemetryData {
  status: string;
  databaseEngine?: string;
  dependencies: {
    postgres: { status: string; latency_ms: number };
    neo4j: { status: string; latency_ms: number };
    redis: { status: string; latency_ms: number };
  };
  version?: string;
  repoCount?: number;
}

export const DocsModal: React.FC<DocsModalProps> = ({ isOpen, onClose }) => {
  const [activeTab, setActiveTab] = useState<'overview' | 'api' | 'algo' | 'ws'>('algo');
  const [copiedEndpoint, setCopiedEndpoint] = useState<string | null>(null);
  const [apiFilter, setApiFilter] = useState<'ALL' | 'GET' | 'POST'>('ALL');
  
  // Real-Time Telemetry State
  const [telemetry, setTelemetry] = useState<TelemetryData | null>(null);
  const [loadingTelemetry, setLoadingTelemetry] = useState(false);
  const [telemetryError, setTelemetryError] = useState<string | null>(null);

  // Live API Testing State
  const [testingEndpoint, setTestingEndpoint] = useState<string | null>(null);
  const [apiTestResults, setApiTestResults] = useState<Record<string, { status: number; time: number; data: any }>>({});

  // Live WebSocket State
  const [wsStatus, setWsStatus] = useState<'connecting' | 'connected' | 'disconnected'>('disconnected');
  const [wsLogs, setWsLogs] = useState<Array<{ id: string; time: string; type: string; payload: any }>>([]);
  const wsRef = useRef<WebSocket | null>(null);

  const activeRepository = useAppStore(state => state.activeRepository);

  // Fetch Backend Telemetry
  const fetchTelemetry = async () => {
    setLoadingTelemetry(true);
    setTelemetryError(null);
    try {
      const [healthRes, versionRes, repoRes] = await Promise.all([
        fetch('/api/v1/health/ready').then(r => r.json()).catch(() => null),
        fetch('/api/v1/health/version').then(r => r.json()).catch(() => null),
        fetch('/api/v1/repositories').then(r => r.json()).catch(() => null)
      ]);

      if (healthRes) {
        setTelemetry({
          status: healthRes.status || 'unknown',
          databaseEngine: healthRes.database_engine,
          dependencies: healthRes.dependencies || {
            postgres: { status: 'unknown', latency_ms: 0 },
            neo4j: { status: 'unknown', latency_ms: 0 },
            redis: { status: 'unknown', latency_ms: 0 }
          },
          version: versionRes?.version || healthRes.version || 'Unknown',
          repoCount: Array.isArray(repoRes) ? repoRes.length : undefined
        });
      } else {
        setTelemetryError('Unable to reach backend health endpoint');
      }
    } catch (err: any) {
      setTelemetryError(err.message || 'Telemetry fetch failed');
    } finally {
      setLoadingTelemetry(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      fetchTelemetry();
    }
  }, [isOpen]);

  // Handle Live WebSocket in Modal
  useEffect(() => {
    if (isOpen && activeTab === 'ws') {
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      const envWsUrl = (import.meta as any).env?.VITE_WS_URL?.replace(/\/+$/, '');
      const token = (() => {
        try {
          return localStorage.getItem('token') || useAppStore.getState().token;
        } catch {
          return useAppStore.getState().token;
        }
      })();
      const tokenParam = token ? `?token=${encodeURIComponent(token)}` : '';
      let wsUrl = '';
      if (envWsUrl) {
        wsUrl = `${envWsUrl}/api/v1/ws/live${tokenParam}`;
      } else {
        wsUrl = `${protocol}//${window.location.host}/api/v1/ws/live${tokenParam}`;
      }

      setWsStatus('connecting');
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        setWsStatus('connected');
        setWsLogs(prev => [
          {
            id: Math.random().toString(36).substring(2, 9),
            time: new Date().toLocaleTimeString(),
            type: 'CONNECTION',
            payload: { status: 'CONNECTED', url: wsUrl, protocol: 'v1.json' }
          },
          ...prev
        ]);
      };

      ws.onmessage = (event) => {
        try {
          const parsed = JSON.parse(event.data);
          setWsLogs(prev => [
            {
              id: Math.random().toString(36).substring(2, 9),
              time: new Date().toLocaleTimeString(),
              type: parsed.type || 'EVENT_STREAM',
              payload: parsed
            },
            ...prev.slice(0, 49)
          ]);
        } catch {
          setWsLogs(prev => [
            {
              id: Math.random().toString(36).substring(2, 9),
              time: new Date().toLocaleTimeString(),
              type: 'RAW_TEXT',
              payload: event.data
            },
            ...prev.slice(0, 49)
          ]);
        }
      };

      ws.onerror = () => {
        setWsStatus('disconnected');
      };

      ws.onclose = () => {
        setWsStatus('disconnected');
      };

      return () => {
        if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING) {
          ws.close();
        }
      };
    }
  }, [isOpen, activeTab]);

  const sendWsPing = () => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      const pingPayload = { action: 'ping', timestamp: Date.now(), client: 'DocsModalConsole' };
      wsRef.current.send(JSON.stringify(pingPayload));
      setWsLogs(prev => [
        {
          id: Math.random().toString(36).substring(2, 9),
          time: new Date().toLocaleTimeString(),
          type: 'PING_SENT',
          payload: pingPayload
        },
        ...prev
      ]);
    }
  };

  const clearWsLogs = () => {
    setWsLogs([]);
  };

  const copySnippet = (text: string, label: string) => {
    navigator.clipboard.writeText(text);
    setCopiedEndpoint(label);
    setTimeout(() => setCopiedEndpoint(null), 1800);
  };

  const testApiEndpoint = async (path: string) => {
    setTestingEndpoint(path);
    const start = performance.now();
    try {
      const realPath = path.replace('{id}', activeRepository?.id || 'demo-id');
      const res = await fetch(realPath);
      const elapsed = Math.round(performance.now() - start);
      let data = null;
      try {
        data = await res.json();
      } catch {
        data = { response: 'non-json' };
      }
      setApiTestResults(prev => ({
        ...prev,
        [path]: { status: res.status, time: elapsed, data }
      }));
    } catch (err: any) {
      const elapsed = Math.round(performance.now() - start);
      setApiTestResults(prev => ({
        ...prev,
        [path]: { status: 500, time: elapsed, data: { error: err.message || 'Fetch failed' } }
      }));
    } finally {
      setTestingEndpoint(null);
    }
  };

  if (!isOpen) return null;

  const apiEndpoints = [
    { 
      method: 'GET', 
      path: '/api/v1/health/ready', 
      category: 'System',
      desc: 'Query system health, database latencies, and service readiness status',
      testable: true 
    },
    { 
      method: 'GET', 
      path: '/api/v1/repositories', 
      category: 'Repositories',
      desc: 'List all connected repositories and their AST indexing status',
      testable: true 
    },
    { 
      method: 'POST', 
      path: '/api/v1/repositories', 
      category: 'Repositories',
      desc: 'Connect and ingest a new GitHub URL or ZIP archive codebase',
      testable: false 
    },
    { 
      method: 'GET', 
      path: '/api/v1/repositories/{id}/graph/nodes', 
      category: 'Graph Analytics',
      desc: 'Retrieve Cytoscape-formatted AST graph nodes and caller/callee edges',
      testable: !!activeRepository 
    },
    { 
      method: 'GET', 
      path: '/api/v1/repositories/{id}/graph/summary', 
      category: 'Graph Analytics',
      desc: 'Get node count and dependency edge count summary for active version',
      testable: !!activeRepository 
    },
    { 
      method: 'POST', 
      path: '/api/v1/repositories/{id}/impact-analysis', 
      category: 'Risk Analysis',
      desc: 'Calculate blast radius and transitive dependency tree for target symbol',
      testable: false 
    },
    { 
      method: 'GET', 
      path: '/api/v1/repositories/{id}/risks', 
      category: 'Risk Analysis',
      desc: 'Detect God classes, circular dependency cycles, and high-churn hotspots',
      testable: !!activeRepository 
    },
  ];

  const filteredEndpoints = apiFilter === 'ALL' 
    ? apiEndpoints 
    : apiEndpoints.filter(ep => ep.method === apiFilter);

  return (
    <div style={{ position: 'fixed', inset: 0, zIndex: 2000, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '24px 16px' }}>
      {/* Backdrop */}
      <div 
        onClick={onClose}
        style={{ position: 'fixed', inset: 0, background: 'rgba(0, 0, 0, 0.85)', backdropFilter: 'blur(24px)', WebkitBackdropFilter: 'blur(24px)' }} 
      />

      {/* Skeuomorphic Modal Frame Container */}
      <div 
        className="skeuo-panel animate-fade-in"
        style={{
          position: 'relative',
          zIndex: 10,
          width: '100%',
          maxWidth: 960,
          height: '88vh',
          maxHeight: 840,
          display: 'flex',
          flexDirection: 'column',
          borderRadius: 24,
          border: '1px solid rgba(255, 255, 255, 0.14)',
          overflow: 'hidden',
          boxShadow: '0 35px 80px -15px rgba(0, 0, 0, 0.9), inset 0 1px 1px 0 rgba(255, 255, 255, 0.22), inset 0 -1px 2px 0 rgba(0, 0, 0, 0.7)',
          background: 'linear-gradient(145deg, #18202a 0%, #0d1218 100%)'
        }}
      >
        {/* Skeuomorphic Header Plate */}
        <div className="skeuo-header-plate" style={{ padding: '18px 26px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
            {/* Extruded Icon Plate */}
            <div className="skeuo-icon-plate" style={{ width: 46, height: 46, borderRadius: 14 }}>
              <BookOpen style={{ width: 22, height: 22, color: '#38bdf8' }} />
            </div>
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 4 }}>
                <span style={{ fontSize: 10, fontWeight: 800, textTransform: 'uppercase', letterSpacing: '0.08em', color: '#38bdf8' }}>
                  Technical Reference
                </span>
                <span className="skeuo-status-badge" style={{ fontSize: 10, padding: '3px 10px' }}>
                  <span className="skeuo-led-lens skeuo-led-lens-active" />
                  v{telemetry?.version || '0.1.0'} Live
                </span>
              </div>
              <h3 style={{ fontSize: 19, fontWeight: 700, color: 'var(--text-primary)', margin: 0, letterSpacing: '-0.02em' }}>
                RepoGenome Technical Documentation
              </h3>
              <p style={{ fontSize: 13, color: 'var(--text-tertiary)', margin: 0, marginTop: 3 }}>
                Graph-indexed AST analysis, verified API reference & infrastructure telemetry
              </p>
            </div>
          </div>

          <button 
            onClick={onClose} 
            className="skeuo-btn" 
            style={{ 
              width: 38, 
              height: 38, 
              padding: 0, 
              borderRadius: 12,
              color: 'var(--text-secondary)'
            }}
            title="Close Documentation"
          >
            <X style={{ width: 18, height: 18 }} />
          </button>
        </div>

        {/* Skeuomorphic Tab Navigation Track */}
        <div style={{ 
          padding: '12px 24px', 
          borderBottom: '1px solid rgba(255, 255, 255, 0.08)', 
          background: 'linear-gradient(180deg, #10161f 0%, #161e29 100%)',
          boxShadow: 'inset 0 2px 6px rgba(0, 0, 0, 0.6)',
          display: 'flex',
          alignItems: 'center',
          gap: 10,
          overflowX: 'auto'
        }}>
          {[
            { id: 'algo', label: 'Graph Algorithms', icon: Network, badge: 'Core Math' },
            { id: 'overview', label: 'Architecture & Telemetry', icon: Cpu, badge: telemetry?.status ? telemetry.status.toUpperCase() : 'System' },
            { id: 'api', label: 'REST API Reference', icon: Code2, badge: `${apiEndpoints.length} Endpoints` },
            { id: 'ws', label: 'Real-Time WebSockets', icon: Radio, badge: wsStatus === 'connected' ? 'Connected' : 'Live Stream' }
          ].map(t => {
            const Icon = t.icon;
            const isActive = activeTab === t.id;
            return (
              <button
                key={t.id}
                onClick={() => setActiveTab(t.id as any)}
                className={`skeuo-btn ${isActive ? 'skeuo-btn-primary pressed' : ''}`}
                style={{
                  borderRadius: 14,
                  padding: '8px 16px',
                  fontSize: 12,
                  fontWeight: 700
                }}
              >
                <Icon style={{ width: 15, height: 15, color: isActive ? '#ffffff' : 'currentColor' }} />
                <span>{t.label}</span>
                {t.badge && (
                  <span className="skeuo-status-badge" style={{ 
                    fontSize: 10, 
                    padding: '1px 8px', 
                    background: isActive ? 'rgba(255, 255, 255, 0.25)' : 'rgba(0, 0, 0, 0.3)',
                    color: isActive ? '#ffffff' : 'var(--text-tertiary)'
                  }}>
                    {t.badge}
                  </span>
                )}
              </button>
            );
          })}
        </div>

        {/* Content Scrollable Body */}
        <div style={{ padding: '28px 32px', overflowY: 'auto', flex: 1, display: 'flex', flexDirection: 'column', gap: 24 }}>
          
          {/* ========================================================================= */}
          {/* TAB: GRAPH ALGORITHMS */}
          {/* ========================================================================= */}
          {activeTab === 'algo' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
              {/* Introduction Banner */}
              <div className="skeuo-card" style={{ padding: 22, borderLeft: '4px solid #38bdf8' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
                  <ShieldCheck style={{ width: 20, height: 20, color: '#38bdf8' }} />
                  <h4 style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
                    Blast Radius & Structural Graph Analytics
                  </h4>
                </div>
                <p style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.7, margin: 0 }}>
                  RepoGenome utilizes targeted graph traversal algorithms to calculate impact propagation, detect tight architectural coupling, and rank risk vectors across Abstract Syntax Trees (AST).
                </p>
              </div>

              {/* ALGORITHM 1: Transitive Blast Radius */}
              <div className="skeuo-card" style={{ padding: 26, display: 'flex', flexDirection: 'column', gap: 18 }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
                  <div>
                    <span className="skeuo-status-badge" style={{ fontSize: 10, padding: '3px 10px', color: '#38bdf8', marginBottom: 8, display: 'inline-flex' }}>
                      IMPACT PROPAGATION
                    </span>
                    <h5 style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
                      1. Transitive Blast Radius Impact Score B(v)
                    </h5>
                  </div>
                  <span style={{ fontSize: 12, color: 'var(--text-tertiary)', fontFamily: 'JetBrains Mono, monospace' }}>
                    Algorithm: Weighted BFS Traversal
                  </span>
                </div>

                <p style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.6, margin: 0 }}>
                  Calculated using Breadth-First Search (BFS) distance weighting, where ripple effect impact decreases inversely with dependency distance <code style={{ color: '#34d399' }}>d</code>:
                </p>

                {/* Mathematical Equation Renderer Box */}
                <div className="skeuo-slot" style={{ padding: 22, borderRadius: 16, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: 16, flexWrap: 'wrap', justifyContent: 'center', fontFamily: 'JetBrains Mono, monospace' }}>
                    <span className="math-symbol" style={{ color: '#ffffff', fontSize: 18 }}>B(v)</span>
                    <span className="math-operator" style={{ fontSize: 18 }}>=</span>

                    {/* Summation notation */}
                    <div className="summation-container">
                      <span className="summation-top">D</span>
                      <span className="summation-symbol">∑</span>
                      <span className="summation-bottom">d=1</span>
                    </div>

                    <span className="math-operator">(</span>
                    
                    {/* Fraction: DirectDependents(v, d) / d */}
                    <div className="fraction">
                      <span className="fraction-numerator" style={{ color: '#38bdf8', fontWeight: 700 }}>DirectDependents(v, d)</span>
                      <span className="fraction-denominator" style={{ color: '#34d399', fontWeight: 700 }}>d</span>
                    </div>

                    <span className="math-operator">)</span>
                    <span className="math-operator">×</span>

                    <span style={{ color: '#c084fc', fontWeight: 700, fontSize: 14 }}>ComplexityWeight</span>
                  </div>
                </div>

                {/* Formula Variable Legend Grid */}
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 12, marginTop: 4 }}>
                  <div className="skeuo-slot" style={{ padding: 14 }}>
                    <div style={{ fontSize: 12, fontWeight: 700, color: '#38bdf8', marginBottom: 4 }}>v (Target Symbol)</div>
                    <div style={{ fontSize: 11, color: 'var(--text-tertiary)', lineHeight: 1.4 }}>
                      The AST function, class, or route node being modified or evaluated.
                    </div>
                  </div>

                  <div className="skeuo-slot" style={{ padding: 14 }}>
                    <div style={{ fontSize: 12, fontWeight: 700, color: '#34d399', marginBottom: 4 }}>d (Dependency Distance)</div>
                    <div style={{ fontSize: 11, color: 'var(--text-tertiary)', lineHeight: 1.4 }}>
                      Graph traversal depth layer (1 = direct caller, 2+ = transitive dependencies).
                    </div>
                  </div>

                  <div className="skeuo-slot" style={{ padding: 14 }}>
                    <div style={{ fontSize: 12, fontWeight: 700, color: '#fbbf24', marginBottom: 4 }}>D (Max Radius Bound)</div>
                    <div style={{ fontSize: 11, color: 'var(--text-tertiary)', lineHeight: 1.4 }}>
                      Traversal cutoff depth limit (default depth: 5 layers).
                    </div>
                  </div>

                  <div className="skeuo-slot" style={{ padding: 14 }}>
                    <div style={{ fontSize: 12, fontWeight: 700, color: '#c084fc', marginBottom: 4 }}>ComplexityWeight</div>
                    <div style={{ fontSize: 11, color: 'var(--text-tertiary)', lineHeight: 1.4 }}>
                      Cyclomatic complexity & historical git churn factor multiplier.
                    </div>
                  </div>
                </div>

                <div className="skeuo-slot" style={{ padding: '12px 16px', fontSize: 12, color: 'var(--text-secondary)', display: 'flex', alignItems: 'center', gap: 10 }}>
                  <Info style={{ width: 15, height: 15, color: '#38bdf8', flexShrink: 0 }} />
                  <span>
                    <strong>Practical Insight:</strong> Direct callers (<code style={{ color: '#34d399' }}>d=1</code>) receive 100% impact weight, while 3rd-level transitive dependents (<code style={{ color: '#34d399' }}>d=3</code>) contribute 33.3% to the total risk score.
                  </span>
                </div>
              </div>

              {/* ALGORITHM 2: Tarjan SCC Cycle Detection */}
              <div className="skeuo-card" style={{ padding: 26, display: 'flex', flexDirection: 'column', gap: 18 }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
                  <div>
                    <span className="skeuo-status-badge" style={{ fontSize: 10, padding: '3px 10px', color: '#34d399', marginBottom: 8, display: 'inline-flex' }}>
                      CIRCULAR CYCLE DETECTION
                    </span>
                    <h5 style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
                      2. Tarjan's Strongly Connected Components (SCC)
                    </h5>
                  </div>
                  <div style={{ display: 'flex', gap: 8 }}>
                    <span className="skeuo-status-badge" style={{ fontSize: 11, color: '#34d399' }}>
                      Time: O(|V| + |E|)
                    </span>
                    <span className="skeuo-status-badge" style={{ fontSize: 11, color: 'var(--text-tertiary)' }}>
                      Space: O(|V|)
                    </span>
                  </div>
                </div>

                <p style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.6, margin: 0 }}>
                  Identifies tight circular dependency loops across files and functions in linear time, exposing architectural risk hotspots and compilation deadlocks:
                </p>

                {/* Mathematical Equation Renderer Box */}
                <div className="skeuo-slot" style={{ padding: 22, borderRadius: 16, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: 15, flexWrap: 'wrap', justifyContent: 'center', fontFamily: 'JetBrains Mono, monospace' }}>
                    <span className="math-symbol" style={{ color: '#34d399' }}>LowLink(v)</span>
                    <span className="math-operator">=</span>
                    <span style={{ color: '#38bdf8', fontWeight: 700 }}>min</span>
                    <span className="math-operator">(</span>
                    <span style={{ color: 'var(--text-primary)' }}>DiscoveryTime(v)</span>
                    <span className="math-operator">,</span>
                    <span className="math-operator">&#123;</span>
                    <span style={{ color: '#34d399' }}>LowLink(w)</span>
                    <span className="math-operator">|</span>
                    <span className="math-operator">(v, w) ∈ E</span>
                    <span className="math-operator">&#125;</span>
                    <span className="math-operator">)</span>
                  </div>
                </div>

                {/* Explanation Card */}
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 12 }}>
                  <div className="skeuo-slot" style={{ padding: 14 }}>
                    <div style={{ fontSize: 12, fontWeight: 700, color: '#34d399', marginBottom: 4 }}>LowLink Value</div>
                    <div style={{ fontSize: 11, color: 'var(--text-tertiary)', lineHeight: 1.4 }}>
                      Smallest node discovery time reachable from vertex <code style={{ color: '#34d399' }}>v</code> through tree or back-edges.
                    </div>
                  </div>

                  <div className="skeuo-slot" style={{ padding: 14 }}>
                    <div style={{ fontSize: 12, fontWeight: 700, color: '#38bdf8', marginBottom: 4 }}>Directed Edge (v, w)</div>
                    <div style={{ fontSize: 11, color: 'var(--text-tertiary)', lineHeight: 1.4 }}>
                      Caller/Callee AST dependency edge where module <code style={{ color: '#38bdf8' }}>v</code> imports or invokes function <code style={{ color: '#38bdf8' }}>w</code>.
                    </div>
                  </div>
                </div>

                {activeRepository && (
                  <div className="skeuo-slot" style={{ padding: '12px 16px', fontSize: 12, color: 'var(--text-secondary)', display: 'flex', alignItems: 'center', gap: 10 }}>
                    <CheckCircle2 style={{ width: 15, height: 15, color: '#34d399', flexShrink: 0 }} />
                    <span>
                      Active Repository context loaded: <strong>{activeRepository.name}</strong> ({activeRepository.branch ? `Branch: ${activeRepository.branch}` : 'Multi-language AST'})
                    </span>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* ========================================================================= */}
          {/* TAB 1: ARCHITECTURE & INFRASTRUCTURE TELEMETRY */}
          {/* ========================================================================= */}
          {activeTab === 'overview' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
              <div>
                <h4 style={{ fontSize: 17, fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>AST Code Genome Architecture</h4>
                <p style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.6, margin: '6px 0 0 0' }}>
                  RepoGenome parses source code ASTs to construct a real-time directed graph connecting functions, classes, database queries, and API endpoints.
                </p>
              </div>

              {/* 3 Pipeline Stages */}
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: 16 }}>
                <div className="skeuo-card" style={{ padding: 20 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
                    <span className="skeuo-status-badge" style={{ fontSize: 11, fontWeight: 800, color: '#38bdf8' }}>
                      01
                    </span>
                    <h5 style={{ fontSize: 14, fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>Tree-Sitter Ingestion</h5>
                  </div>
                  <p style={{ fontSize: 12, color: 'var(--text-tertiary)', margin: 0, lineHeight: 1.5 }}>
                    Multi-language AST parser extracting function definitions, imports, database queries, and route decorators across Python, TypeScript, and Java.
                  </p>
                </div>

                <div className="skeuo-card" style={{ padding: 20 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
                    <span className="skeuo-status-badge" style={{ fontSize: 11, fontWeight: 800, color: '#34d399' }}>
                      02
                    </span>
                    <h5 style={{ fontSize: 14, fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>Cypher Graph DB</h5>
                  </div>
                  <p style={{ fontSize: 12, color: 'var(--text-tertiary)', margin: 0, lineHeight: 1.5 }}>
                    Indexed AST symbol nodes and directed caller/callee edges stored with high-performance transitive querying and blast radius calculation.
                  </p>
                </div>

                <div className="skeuo-card" style={{ padding: 20 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
                    <span className="skeuo-status-badge" style={{ fontSize: 11, fontWeight: 800, color: '#fbbf24' }}>
                      03
                    </span>
                    <h5 style={{ fontSize: 14, fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>Impact & Risk Vectors</h5>
                  </div>
                  <p style={{ fontSize: 12, color: 'var(--text-tertiary)', margin: 0, lineHeight: 1.5 }}>
                    Real-time BFS transitive impact score computation, Tarjan SCC cycle detection, and high-churn risk hotspots ranking.
                  </p>
                </div>
              </div>

              {/* Infrastructure Telemetry Panel */}
              <div className="skeuo-card" style={{ padding: 24 }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 18 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                    <Activity style={{ width: 20, height: 20, color: '#38bdf8' }} />
                    <h5 style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>Live Backend Infrastructure Telemetry</h5>
                  </div>
                  <button 
                    onClick={fetchTelemetry}
                    className="skeuo-btn"
                    disabled={loadingTelemetry}
                    style={{ padding: '6px 14px', fontSize: 12, display: 'flex', alignItems: 'center', gap: 6 }}
                  >
                    <RefreshCw style={{ width: 13, height: 13, animation: loadingTelemetry ? 'spin 1s linear infinite' : 'none' }} />
                    <span>Refresh Meters</span>
                  </button>
                </div>

                {telemetryError ? (
                  <div className="skeuo-slot" style={{ padding: 14, color: '#ef4444', fontSize: 13, display: 'flex', alignItems: 'center', gap: 8 }}>
                    <AlertCircle style={{ width: 16, height: 16 }} />
                    <span>{telemetryError}</span>
                  </div>
                ) : (
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 14 }}>
                    {/* Meter 1 */}
                    <div className="skeuo-slot" style={{ padding: 16 }}>
                      <div style={{ fontSize: 11, color: 'var(--text-tertiary)', marginBottom: 8, fontWeight: 600 }}>FastAPI Core Engine</div>
                      <div style={{ fontSize: 13, fontWeight: 700, color: telemetry?.status === 'ok' ? '#34d399' : '#fbbf24', display: 'flex', alignItems: 'center', gap: 8 }}>
                        <span className={`skeuo-led-lens ${telemetry?.status === 'ok' ? 'skeuo-led-lens-active' : 'skeuo-led-lens-warning'}`} />
                        <span>{loadingTelemetry ? 'CHECKING...' : telemetry?.status ? `${telemetry.status.toUpperCase()} (200 OK)` : 'HEALTHY (200 OK)'}</span>
                      </div>
                    </div>

                    {/* Meter 2 */}
                    <div className="skeuo-slot" style={{ padding: 16 }}>
                      <div style={{ fontSize: 11, color: 'var(--text-tertiary)', marginBottom: 8, fontWeight: 600 }}>{telemetry?.databaseEngine === 'sqlite' ? 'SQLite (local)' : telemetry?.databaseEngine === 'postgresql' ? 'PostgreSQL' : 'Database'}</div>
                      <div style={{ fontSize: 13, fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: 6, justifyContent: 'space-between' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                          <Database style={{ width: 15, height: 15, color: '#38bdf8' }} />
                          <span>{telemetry?.dependencies?.postgres?.latency_ms ?? 0} ms</span>
                        </div>
                        <span className="skeuo-status-badge" style={{ fontSize: 10, padding: '2px 8px' }}>
                          <span className={`skeuo-led-lens ${telemetry?.dependencies?.postgres?.status === 'ok' ? 'skeuo-led-lens-active' : 'skeuo-led-lens-warning'}`} />
                          {(telemetry?.dependencies?.postgres?.status || 'ok').toUpperCase()}
                        </span>
                      </div>
                    </div>

                    {/* Meter 3 */}
                    <div className="skeuo-slot" style={{ padding: 16 }}>
                      <div style={{ fontSize: 11, color: 'var(--text-tertiary)', marginBottom: 8, fontWeight: 600 }}>Neo4j AST Graph DB</div>
                      <div style={{ fontSize: 13, fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: 6, justifyContent: 'space-between' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                          <Server style={{ width: 15, height: 15, color: '#34d399' }} />
                          <span>{telemetry?.dependencies?.neo4j?.latency_ms ?? 0} ms</span>
                        </div>
                        <span className="skeuo-status-badge" style={{ fontSize: 10, padding: '2px 8px' }}>
                          <span className={`skeuo-led-lens ${telemetry?.dependencies?.neo4j?.status === 'ok' ? 'skeuo-led-lens-active' : 'skeuo-led-lens-warning'}`} />
                          {(telemetry?.dependencies?.neo4j?.status || 'degraded').toUpperCase()}
                        </span>
                      </div>
                    </div>

                    {/* Meter 4 */}
                    <div className="skeuo-slot" style={{ padding: 16 }}>
                      <div style={{ fontSize: 11, color: 'var(--text-tertiary)', marginBottom: 8, fontWeight: 600 }}>Redis Telemetry Bus</div>
                      <div style={{ fontSize: 13, fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: 6, justifyContent: 'space-between' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                          <Radio style={{ width: 15, height: 15, color: '#fbbf24' }} />
                          <span>{telemetry?.dependencies?.redis?.latency_ms ?? 0} ms</span>
                        </div>
                        <span className="skeuo-status-badge" style={{ fontSize: 10, padding: '2px 8px' }}>
                          <span className={`skeuo-led-lens ${telemetry?.dependencies?.redis?.status === 'ok' ? 'skeuo-led-lens-active' : 'skeuo-led-lens-warning'}`} />
                          {(telemetry?.dependencies?.redis?.status || 'degraded').toUpperCase()}
                        </span>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* ========================================================================= */}
          {/* TAB 2: REST API REFERENCE */}
          {/* ========================================================================= */}
          {activeTab === 'api' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
                <div>
                  <h4 style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>Verified FastAPI REST Endpoints</h4>
                  <p style={{ fontSize: 12, color: 'var(--text-tertiary)', margin: '3px 0 0 0' }}>
                    Base Endpoint: <code style={{ color: '#38bdf8' }}>http://localhost:8000</code>
                  </p>
                </div>

                {/* Filter buttons */}
                <div style={{ display: 'flex', gap: 6 }}>
                  {(['ALL', 'GET', 'POST'] as const).map(f => (
                    <button
                      key={f}
                      onClick={() => setApiFilter(f)}
                      className={`skeuo-btn ${apiFilter === f ? 'skeuo-btn-primary pressed' : ''}`}
                      style={{ padding: '5px 14px', fontSize: 11, fontWeight: 700 }}
                    >
                      {f}
                    </button>
                  ))}
                </div>
              </div>

              {filteredEndpoints.map(ep => {
                const testResult = apiTestResults[ep.path];
                const isTesting = testingEndpoint === ep.path;

                return (
                  <div key={ep.path} className="skeuo-card" style={{ padding: 20, display: 'flex', flexDirection: 'column', gap: 14 }}>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                        <span className="skeuo-status-badge" style={{ color: ep.method === 'GET' ? '#34d399' : '#38bdf8', fontWeight: 800 }}>
                          {ep.method}
                        </span>
                        <span style={{ fontFamily: 'JetBrains Mono, monospace', fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>
                          {ep.path}
                        </span>
                      </div>
                      
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                        {ep.testable && (
                          <button
                            onClick={() => testApiEndpoint(ep.path)}
                            disabled={isTesting}
                            className="skeuo-btn"
                            style={{ padding: '5px 12px', fontSize: 11 }}
                          >
                            <Play style={{ width: 12, height: 12, color: '#34d399' }} />
                            <span>{isTesting ? 'Testing...' : 'Test Live'}</span>
                          </button>
                        )}
                        <button
                          onClick={() => copySnippet(`curl -X ${ep.method} http://localhost:8000${ep.path}`, ep.path)}
                          className="skeuo-btn"
                          style={{ padding: '5px 12px', fontSize: 11 }}
                        >
                          {copiedEndpoint === ep.path ? <Check style={{ width: 12, height: 12, color: '#34d399' }} /> : <Copy style={{ width: 12, height: 12 }} />}
                          <span>{copiedEndpoint === ep.path ? 'Copied' : 'Copy cURL'}</span>
                        </button>
                      </div>
                    </div>

                    <p style={{ fontSize: 12, color: 'var(--text-tertiary)', margin: 0, lineHeight: 1.5 }}>
                      {ep.desc}
                    </p>

                    {/* Live Test Output Panel */}
                    {testResult && (
                      <div className="skeuo-slot" style={{ padding: 14, fontSize: 12 }}>
                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 8 }}>
                          <span style={{ color: testResult.status < 400 ? '#34d399' : '#ef4444', fontWeight: 700, display: 'flex', alignItems: 'center', gap: 6 }}>
                            <CheckCircle2 style={{ width: 14, height: 14 }} />
                            HTTP {testResult.status} {testResult.status < 400 ? 'OK' : 'Error'}
                          </span>
                          <span style={{ color: 'var(--text-tertiary)', fontSize: 11 }}>Latency: {testResult.time} ms</span>
                        </div>
                        <pre style={{ margin: 0, color: '#38bdf8', fontFamily: 'JetBrains Mono, monospace', fontSize: 11, maxHeight: 160, overflowY: 'auto' }}>
                          {JSON.stringify(testResult.data, null, 2)}
                        </pre>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}

          {/* ========================================================================= */}
          {/* TAB 4: REAL-TIME WEBSOCKETS */}
          {/* ========================================================================= */}
          {activeTab === 'ws' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
                <div>
                  <h4 style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>Live WebSocket Progress Stream</h4>
                  <p style={{ fontSize: 12, color: 'var(--text-tertiary)', margin: '3px 0 0 0' }}>
                    Connected to <code style={{ color: '#34d399' }}>ws://localhost:8000/api/v1/ws/live</code>
                  </p>
                </div>
                
                <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                  <div className="skeuo-status-badge">
                    <span className={`skeuo-led-lens ${wsStatus === 'connected' ? 'skeuo-led-lens-active' : wsStatus === 'connecting' ? 'skeuo-led-lens-warning' : 'skeuo-led-lens-danger'}`} />
                    <span style={{ color: wsStatus === 'connected' ? '#34d399' : wsStatus === 'connecting' ? '#fbbf24' : '#ef4444' }}>
                      {wsStatus.toUpperCase()}
                    </span>
                  </div>

                  <button
                    onClick={sendWsPing}
                    disabled={wsStatus !== 'connected'}
                    className="skeuo-btn skeuo-btn-primary"
                    style={{ padding: '6px 14px', fontSize: 11 }}
                  >
                    <Send style={{ width: 12, height: 12 }} />
                    <span>Send Ping</span>
                  </button>

                  <button
                    onClick={clearWsLogs}
                    className="skeuo-btn"
                    style={{ padding: '6px 14px', fontSize: 11 }}
                  >
                    <span>Clear Stream</span>
                  </button>
                </div>
              </div>

              {/* Terminal Frame */}
              <div 
                className="skeuo-slot"
                style={{ 
                  padding: 18,
                  minHeight: 320,
                  maxHeight: 420,
                  overflowY: 'auto',
                  fontFamily: 'JetBrains Mono, monospace',
                  fontSize: 12,
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 10,
                  borderRadius: 18
                }}
              >
                {wsLogs.length === 0 ? (
                  <div style={{ color: 'var(--text-tertiary)', textAlign: 'center', padding: '60px 0', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 10 }}>
                    <Terminal style={{ width: 28, height: 28, color: '#38bdf8', opacity: 0.7 }} />
                    <span>Listening for live WebSocket events... (Click "Send Ping" to trigger test frames)</span>
                  </div>
                ) : (
                  wsLogs.map(log => (
                    <div key={log.id} style={{ display: 'flex', flexDirection: 'column', gap: 4, paddingBottom: 8, borderBottom: '1px dashed rgba(255,255,255,0.08)' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                        <span style={{ color: 'var(--text-tertiary)', fontSize: 10 }}>[{log.time}]</span>
                        <span className="skeuo-status-badge" style={{ fontSize: 9, padding: '1px 6px', color: log.type === 'PING_SENT' ? '#38bdf8' : '#34d399' }}>
                          {log.type}
                        </span>
                      </div>
                      <pre style={{ margin: 0, color: '#34d399', fontSize: 11, overflowX: 'auto', lineHeight: 1.4 }}>
                        {JSON.stringify(log.payload, null, 2)}
                      </pre>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}

        </div>
      </div>
    </div>
  );
};

export default DocsModal;
