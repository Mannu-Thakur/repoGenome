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
          status: healthRes.status || 'ok',
          dependencies: healthRes.dependencies || {
            postgres: { status: 'unknown', latency_ms: 0 },
            neo4j: { status: 'unknown', latency_ms: 0 },
            redis: { status: 'unknown', latency_ms: 0 }
          },
          version: versionRes?.version || healthRes.version || '0.1.0',
          repoCount: Array.isArray(repoRes) ? repoRes.length : 0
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
      const host = window.location.port === '5173' ? 'localhost:8000' : window.location.host;
      const wsUrl = `${protocol}//${host}/api/v1/ws/live`;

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
        style={{ position: 'fixed', inset: 0, background: 'rgba(0, 0, 0, 0.78)', backdropFilter: 'blur(20px)', WebkitBackdropFilter: 'blur(20px)' }} 
      />

      {/* Modal Container */}
      <div 
        className="glass-panel animate-fade-in"
        style={{
          position: 'relative',
          zIndex: 10,
          width: '100%',
          maxWidth: 960,
          height: '88vh',
          maxHeight: 840,
          display: 'flex',
          flexDirection: 'column',
          borderRadius: 'var(--radius-xl)',
          border: '1px solid rgba(255, 255, 255, 0.25)',
          overflow: 'hidden',
          boxShadow: 'var(--glass-shadow-lg), 0 25px 60px -15px rgba(0, 0, 0, 0.75)',
          background: 'var(--glass-bg)'
        }}
      >
        {/* Modern Header */}
        <div style={{ 
          padding: '20px 28px', 
          borderBottom: '1px solid var(--glass-border)', 
          display: 'flex', 
          alignItems: 'center', 
          justifyContent: 'space-between', 
          background: 'rgba(0, 0, 0, 0.25)',
          backdropFilter: 'blur(10px)'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
            <div style={{ 
              width: 44, 
              height: 44, 
              borderRadius: 'var(--radius-md)', 
              background: 'linear-gradient(135deg, rgba(56, 189, 248, 0.2) 0%, rgba(52, 211, 153, 0.15) 100%)', 
              border: '1px solid rgba(56, 189, 248, 0.35)', 
              display: 'flex', 
              alignItems: 'center', 
              justifyContent: 'center', 
              color: '#38bdf8',
              boxShadow: '0 0 20px rgba(56, 189, 248, 0.2)'
            }}>
              <BookOpen style={{ width: 22, height: 22 }} />
            </div>
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 3 }}>
                <span style={{ fontSize: 10, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', color: '#38bdf8' }}>
                  Technical Reference
                </span>
                <span className="badge badge-info" style={{ fontSize: 10, padding: '2px 8px', borderRadius: 99, display: 'flex', alignItems: 'center', gap: 5 }}>
                  <span style={{ width: 6, height: 6, borderRadius: '50%', background: '#34d399', boxShadow: '0 0 6px #34d399' }} />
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
            className="icon-btn" 
            style={{ 
              padding: 8, 
              borderRadius: 'var(--radius-md)',
              background: 'rgba(255, 255, 255, 0.06)', 
              border: '1px solid var(--glass-border)',
              color: 'var(--text-secondary)'
            }}
          >
            <X style={{ width: 20, height: 20 }} />
          </button>
        </div>

        {/* Tab Navigation Pill Bar */}
        <div style={{ 
          padding: '12px 24px', 
          borderBottom: '1px solid var(--glass-border)', 
          background: 'rgba(0, 0, 0, 0.15)',
          display: 'flex',
          alignItems: 'center',
          gap: 8,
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
                className={`doc-pill-tab ${isActive ? 'active' : ''}`}
              >
                <Icon style={{ width: 15, height: 15, color: isActive ? '#38bdf8' : 'currentColor' }} />
                <span>{t.label}</span>
                {t.badge && (
                  <span style={{ 
                    fontSize: 10, 
                    padding: '1px 6px', 
                    borderRadius: 99, 
                    background: isActive ? 'rgba(56, 189, 248, 0.25)' : 'rgba(255, 255, 255, 0.08)',
                    color: isActive ? '#38bdf8' : 'var(--text-tertiary)',
                    fontWeight: 600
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
          {/* TAB: GRAPH ALGORITHMS (RESTRUCTURED & HIGH LEGIBILITY MATH DESIGN) */}
          {/* ========================================================================= */}
          {activeTab === 'algo' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
              {/* Introduction Banner */}
              <div className="glass-card" style={{ padding: 20, borderLeft: '4px solid #38bdf8' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
                  <ShieldCheck style={{ width: 18, height: 18, color: '#38bdf8' }} />
                  <h4 style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
                    Blast Radius & Structural Graph Analytics
                  </h4>
                </div>
                <p style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.7, margin: 0 }}>
                  RepoGenome utilizes targeted graph traversal algorithms to calculate impact propagation, detect tight architectural coupling, and rank risk vectors across Abstract Syntax Trees (AST).
                </p>
              </div>

              {/* ALGORITHM 1: Transitive Blast Radius */}
              <div className="glass-card" style={{ padding: 24, display: 'flex', flexDirection: 'column', gap: 16 }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
                  <div>
                    <span className="badge badge-info" style={{ fontSize: 10, padding: '2px 8px', marginBottom: 6, display: 'inline-block' }}>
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
                <div className="math-formula-box">
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 16, flexWrap: 'wrap', justifyContent: 'center' }}>
                    <span className="math-symbol" style={{ color: '#ffffff' }}>B(v)</span>
                    <span className="math-operator">=</span>

                    {/* Summation notation */}
                    <div className="summation-container">
                      <span className="summation-top">D</span>
                      <span className="summation-symbol">∑</span>
                      <span className="summation-bottom">d=1</span>
                    </div>

                    <span className="math-operator">(</span>
                    
                    {/* Fraction: DirectDependents(v, d) / d */}
                    <div className="fraction">
                      <span className="fraction-numerator">DirectDependents(v, d)</span>
                      <span className="fraction-denominator">d</span>
                    </div>

                    <span className="math-operator">)</span>
                    <span className="math-operator">×</span>

                    <span style={{ color: '#c084fc', fontWeight: 600, fontSize: 14 }}>ComplexityWeight</span>
                  </div>
                </div>

                {/* Formula Variable Legend Grid */}
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 12, marginTop: 4 }}>
                  <div style={{ background: 'rgba(0,0,0,0.25)', padding: 12, borderRadius: 'var(--radius-sm)', border: '1px solid var(--glass-border)' }}>
                    <div style={{ fontSize: 12, fontWeight: 700, color: '#38bdf8', marginBottom: 4 }}>v (Target Symbol)</div>
                    <div style={{ fontSize: 11, color: 'var(--text-tertiary)', lineHeight: 1.4 }}>
                      The AST function, class, or route node being modified or evaluated.
                    </div>
                  </div>

                  <div style={{ background: 'rgba(0,0,0,0.25)', padding: 12, borderRadius: 'var(--radius-sm)', border: '1px solid var(--glass-border)' }}>
                    <div style={{ fontSize: 12, fontWeight: 700, color: '#34d399', marginBottom: 4 }}>d (Dependency Distance)</div>
                    <div style={{ fontSize: 11, color: 'var(--text-tertiary)', lineHeight: 1.4 }}>
                      Graph traversal depth layer (1 = direct caller, 2+ = transitive dependencies).
                    </div>
                  </div>

                  <div style={{ background: 'rgba(0,0,0,0.25)', padding: 12, borderRadius: 'var(--radius-sm)', border: '1px solid var(--glass-border)' }}>
                    <div style={{ fontSize: 12, fontWeight: 700, color: '#fbbf24', marginBottom: 4 }}>D (Max Radius Bound)</div>
                    <div style={{ fontSize: 11, color: 'var(--text-tertiary)', lineHeight: 1.4 }}>
                      Traversal cutoff depth limit (default depth: 5 layers).
                    </div>
                  </div>

                  <div style={{ background: 'rgba(0,0,0,0.25)', padding: 12, borderRadius: 'var(--radius-sm)', border: '1px solid var(--glass-border)' }}>
                    <div style={{ fontSize: 12, fontWeight: 700, color: '#c084fc', marginBottom: 4 }}>ComplexityWeight</div>
                    <div style={{ fontSize: 11, color: 'var(--text-tertiary)', lineHeight: 1.4 }}>
                      Cyclomatic complexity & historical git churn factor multiplier.
                    </div>
                  </div>
                </div>

                <div style={{ background: 'rgba(56, 189, 248, 0.08)', padding: '10px 14px', borderRadius: 'var(--radius-sm)', border: '1px solid rgba(56, 189, 248, 0.2)', fontSize: 12, color: 'var(--text-secondary)', display: 'flex', alignItems: 'center', gap: 8 }}>
                  <Info style={{ width: 14, height: 14, color: '#38bdf8', flexShrink: 0 }} />
                  <span>
                    <strong>Practical Insight:</strong> Direct callers (<code style={{ color: '#34d399' }}>d=1</code>) receive 100% impact weight, while 3rd-level transitive dependents (<code style={{ color: '#34d399' }}>d=3</code>) contribute 33.3% to the total risk score.
                  </span>
                </div>
              </div>

              {/* ALGORITHM 2: Tarjan SCC Cycle Detection */}
              <div className="glass-card" style={{ padding: 24, display: 'flex', flexDirection: 'column', gap: 16 }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
                  <div>
                    <span className="badge badge-success" style={{ fontSize: 10, padding: '2px 8px', marginBottom: 6, display: 'inline-block' }}>
                      CIRCULAR CYCLE DETECTION
                    </span>
                    <h5 style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
                      2. Tarjan's Strongly Connected Components (SCC)
                    </h5>
                  </div>
                  <div style={{ display: 'flex', gap: 8 }}>
                    <span style={{ fontSize: 11, padding: '2px 8px', borderRadius: 99, background: 'rgba(52, 211, 153, 0.15)', color: '#34d399', fontWeight: 600 }}>
                      Time: O(|V| + |E|)
                    </span>
                    <span style={{ fontSize: 11, padding: '2px 8px', borderRadius: 99, background: 'rgba(255, 255, 255, 0.08)', color: 'var(--text-tertiary)', fontWeight: 600 }}>
                      Space: O(|V|)
                    </span>
                  </div>
                </div>

                <p style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.6, margin: 0 }}>
                  Identifies tight circular dependency loops across files and functions in linear time, exposing architectural risk hotspots and compilation deadlocks:
                </p>

                {/* Mathematical Equation Renderer Box */}
                <div className="math-formula-box">
                  <div style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: 15, flexWrap: 'wrap', justifyContent: 'center' }}>
                    <span className="math-symbol" style={{ color: '#34d399' }}>LowLink(v)</span>
                    <span className="math-operator">=</span>
                    <span style={{ color: '#38bdf8', fontWeight: 600 }}>min</span>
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
                  <div style={{ background: 'rgba(0,0,0,0.25)', padding: 12, borderRadius: 'var(--radius-sm)', border: '1px solid var(--glass-border)' }}>
                    <div style={{ fontSize: 12, fontWeight: 700, color: '#34d399', marginBottom: 4 }}>LowLink Value</div>
                    <div style={{ fontSize: 11, color: 'var(--text-tertiary)', lineHeight: 1.4 }}>
                      Smallest node discovery time reachable from vertex <code style={{ color: '#34d399' }}>v</code> through tree or back-edges.
                    </div>
                  </div>

                  <div style={{ background: 'rgba(0,0,0,0.25)', padding: 12, borderRadius: 'var(--radius-sm)', border: '1px solid var(--glass-border)' }}>
                    <div style={{ fontSize: 12, fontWeight: 700, color: '#38bdf8', marginBottom: 4 }}>Directed Edge (v, w)</div>
                    <div style={{ fontSize: 11, color: 'var(--text-tertiary)', lineHeight: 1.4 }}>
                      Caller/Callee AST dependency edge where module <code style={{ color: '#38bdf8' }}>v</code> imports or invokes function <code style={{ color: '#38bdf8' }}>w</code>.
                    </div>
                  </div>
                </div>

                {activeRepository && (
                  <div style={{ background: 'rgba(52, 211, 153, 0.08)', padding: '10px 14px', borderRadius: 'var(--radius-sm)', border: '1px solid rgba(52, 211, 153, 0.2)', fontSize: 12, color: 'var(--text-secondary)', display: 'flex', alignItems: 'center', gap: 8 }}>
                    <CheckCircle2 style={{ width: 14, height: 14, color: '#34d399', flexShrink: 0 }} />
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
            <div style={{ display: 'flex', flexDirection: 'column', gap: 22 }}>
              <div>
                <h4 style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>AST Code Genome Architecture</h4>
                <p style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.6, margin: '6px 0 0 0' }}>
                  RepoGenome parses source code ASTs to construct a real-time directed graph connecting functions, classes, database queries, and API endpoints.
                </p>
              </div>

              {/* 3 Pipeline Stages */}
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: 14 }}>
                <div className="glass-card" style={{ padding: 18, position: 'relative' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
                    <span style={{ fontSize: 11, fontWeight: 800, color: '#38bdf8', padding: '2px 6px', background: 'rgba(56, 189, 248, 0.15)', borderRadius: 4 }}>
                      01
                    </span>
                    <h5 style={{ fontSize: 14, fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>Tree-Sitter Ingestion</h5>
                  </div>
                  <p style={{ fontSize: 12, color: 'var(--text-tertiary)', margin: 0, lineHeight: 1.5 }}>
                    Multi-language AST parser extracting function definitions, imports, database queries, and route decorators across Python, TypeScript, and Java.
                  </p>
                </div>

                <div className="glass-card" style={{ padding: 18, position: 'relative' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
                    <span style={{ fontSize: 11, fontWeight: 800, color: '#34d399', padding: '2px 6px', background: 'rgba(52, 211, 153, 0.15)', borderRadius: 4 }}>
                      02
                    </span>
                    <h5 style={{ fontSize: 14, fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>Cypher Graph DB</h5>
                  </div>
                  <p style={{ fontSize: 12, color: 'var(--text-tertiary)', margin: 0, lineHeight: 1.5 }}>
                    Indexed AST symbol nodes and directed caller/callee edges stored with high-performance transitive querying and blast radius calculation.
                  </p>
                </div>

                <div className="glass-card" style={{ padding: 18, position: 'relative' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
                    <span style={{ fontSize: 11, fontWeight: 800, color: '#fbbf24', padding: '2px 6px', background: 'rgba(251, 191, 36, 0.15)', borderRadius: 4 }}>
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
              <div className="glass-panel" style={{ padding: 20, borderRadius: 'var(--radius-lg)', border: '1px solid var(--glass-border-hover)' }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                    <Activity style={{ width: 18, height: 18, color: '#38bdf8' }} />
                    <h5 style={{ fontSize: 15, fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>Live Backend Infrastructure Telemetry</h5>
                  </div>
                  <button 
                    onClick={fetchTelemetry}
                    className="icon-btn"
                    disabled={loadingTelemetry}
                    style={{ padding: '6px 12px', fontSize: 12, display: 'flex', alignItems: 'center', gap: 6, borderRadius: 'var(--radius-sm)' }}
                  >
                    <RefreshCw style={{ width: 13, height: 13, animation: loadingTelemetry ? 'spin 1s linear infinite' : 'none' }} />
                    <span>Refresh</span>
                  </button>
                </div>

                {telemetryError ? (
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: '#ef4444', fontSize: 13 }}>
                    <AlertCircle style={{ width: 16, height: 16 }} />
                    <span>{telemetryError}</span>
                  </div>
                ) : (
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 14 }}>
                    <div style={{ background: 'rgba(0,0,0,0.3)', padding: 14, borderRadius: 'var(--radius-md)', border: '1px solid var(--glass-border)' }}>
                      <div style={{ fontSize: 11, color: 'var(--text-tertiary)', marginBottom: 6 }}>FastAPI Core</div>
                      <div style={{ fontSize: 13, fontWeight: 700, color: telemetry?.status === 'ok' ? '#34d399' : '#fbbf24', display: 'flex', alignItems: 'center', gap: 6 }}>
                        <CheckCircle2 style={{ width: 15, height: 15 }} />
                        <span>{loadingTelemetry ? 'CHECKING...' : telemetry?.status ? `${telemetry.status.toUpperCase()} (200 OK)` : 'HEALTHY (200 OK)'}</span>
                      </div>
                    </div>

                    <div style={{ background: 'rgba(0,0,0,0.3)', padding: 14, borderRadius: 'var(--radius-md)', border: '1px solid var(--glass-border)' }}>
                      <div style={{ fontSize: 11, color: 'var(--text-tertiary)', marginBottom: 6 }}>PostgreSQL Storage</div>
                      <div style={{ fontSize: 13, fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: 6, justifyContent: 'space-between' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                          <Database style={{ width: 15, height: 15, color: '#38bdf8' }} />
                          <span>{telemetry?.dependencies?.postgres?.latency_ms ?? 0} ms latency</span>
                        </div>
                        <span className={`badge ${telemetry?.dependencies?.postgres?.status === 'ok' ? 'badge-success' : 'badge-warning'}`} style={{ fontSize: 10 }}>
                          {(telemetry?.dependencies?.postgres?.status || 'ok').toUpperCase()}
                        </span>
                      </div>
                    </div>

                    <div style={{ background: 'rgba(0,0,0,0.3)', padding: 14, borderRadius: 'var(--radius-md)', border: '1px solid var(--glass-border)' }}>
                      <div style={{ fontSize: 11, color: 'var(--text-tertiary)', marginBottom: 6 }}>Neo4j Graph Engine</div>
                      <div style={{ fontSize: 13, fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: 6, justifyContent: 'space-between' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                          <Server style={{ width: 15, height: 15, color: '#34d399' }} />
                          <span>{telemetry?.dependencies?.neo4j?.latency_ms ?? 0} ms latency</span>
                        </div>
                        <span className={`badge ${telemetry?.dependencies?.neo4j?.status === 'ok' ? 'badge-success' : 'badge-warning'}`} style={{ fontSize: 10 }}>
                          {(telemetry?.dependencies?.neo4j?.status || 'degraded').toUpperCase()}
                        </span>
                      </div>
                    </div>

                    <div style={{ background: 'rgba(0,0,0,0.3)', padding: 14, borderRadius: 'var(--radius-md)', border: '1px solid var(--glass-border)' }}>
                      <div style={{ fontSize: 11, color: 'var(--text-tertiary)', marginBottom: 6 }}>Redis Event Stream</div>
                      <div style={{ fontSize: 13, fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: 6, justifyContent: 'space-between' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                          <Radio style={{ width: 15, height: 15, color: '#fbbf24' }} />
                          <span>{telemetry?.dependencies?.redis?.latency_ms ?? 0} ms latency</span>
                        </div>
                        <span className={`badge ${telemetry?.dependencies?.redis?.status === 'ok' ? 'badge-success' : 'badge-warning'}`} style={{ fontSize: 10 }}>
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
            <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
                <div>
                  <h4 style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>Verified FastAPI REST Endpoints</h4>
                  <p style={{ fontSize: 12, color: 'var(--text-tertiary)', margin: '3px 0 0 0' }}>
                    Base Endpoint: <code style={{ color: '#38bdf8' }}>http://localhost:8000</code>
                  </p>
                </div>

                {/* Filter buttons */}
                <div style={{ display: 'flex', gap: 6, background: 'rgba(0,0,0,0.2)', padding: 3, borderRadius: 'var(--radius-md)', border: '1px solid var(--glass-border)' }}>
                  {(['ALL', 'GET', 'POST'] as const).map(f => (
                    <button
                      key={f}
                      onClick={() => setApiFilter(f)}
                      style={{
                        padding: '4px 12px',
                        fontSize: 11,
                        fontWeight: 600,
                        borderRadius: 'var(--radius-sm)',
                        border: 'none',
                        background: apiFilter === f ? 'var(--glass-bg-hover)' : 'transparent',
                        color: apiFilter === f ? 'var(--text-primary)' : 'var(--text-tertiary)',
                        cursor: 'pointer'
                      }}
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
                  <div key={ep.path} className="glass-card" style={{ padding: 18, display: 'flex', flexDirection: 'column', gap: 12 }}>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                        <span className={`badge ${ep.method === 'GET' ? 'badge-success' : 'badge-info'}`} style={{ fontWeight: 700 }}>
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
                            className="icon-btn"
                            style={{ padding: '4px 10px', fontSize: 11, display: 'flex', alignItems: 'center', gap: 5, borderRadius: 'var(--radius-sm)' }}
                          >
                            <Play style={{ width: 11, height: 11, color: '#34d399' }} />
                            <span>{isTesting ? 'Testing...' : 'Test Live'}</span>
                          </button>
                        )}
                        <button
                          onClick={() => copySnippet(`curl -X ${ep.method} http://localhost:8000${ep.path}`, ep.path)}
                          className="icon-btn"
                          style={{ padding: '4px 10px', fontSize: 11, borderRadius: 'var(--radius-sm)' }}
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
                      <div style={{ background: 'rgba(15, 23, 42, 0.7)', padding: 12, borderRadius: 'var(--radius-md)', border: '1px solid var(--glass-border)', fontSize: 12 }}>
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
                  <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, fontWeight: 600, padding: '4px 10px', background: 'rgba(0,0,0,0.2)', borderRadius: 99, border: '1px solid var(--glass-border)' }}>
                    <span style={{ 
                      width: 8, height: 8, borderRadius: '50%', 
                      background: wsStatus === 'connected' ? '#34d399' : wsStatus === 'connecting' ? '#fbbf24' : '#ef4444',
                      boxShadow: wsStatus === 'connected' ? '0 0 8px #34d399' : 'none'
                    }} />
                    <span style={{ color: wsStatus === 'connected' ? '#34d399' : wsStatus === 'connecting' ? '#fbbf24' : '#ef4444' }}>
                      {wsStatus.toUpperCase()}
                    </span>
                  </div>

                  <button
                    onClick={sendWsPing}
                    disabled={wsStatus !== 'connected'}
                    className="icon-btn"
                    style={{ padding: '6px 12px', fontSize: 11, display: 'flex', alignItems: 'center', gap: 6, borderRadius: 'var(--radius-sm)' }}
                  >
                    <Send style={{ width: 12, height: 12 }} />
                    <span>Send Ping</span>
                  </button>

                  <button
                    onClick={clearWsLogs}
                    className="icon-btn"
                    style={{ padding: '6px 12px', fontSize: 11, borderRadius: 'var(--radius-sm)' }}
                  >
                    <span>Clear Stream</span>
                  </button>
                </div>
              </div>

              {/* Terminal Frame */}
              <div 
                style={{ 
                  background: 'rgba(15, 23, 42, 0.85)', 
                  borderRadius: 'var(--radius-lg)', 
                  border: '1px solid rgba(255, 255, 255, 0.12)',
                  padding: 16,
                  minHeight: 300,
                  maxHeight: 400,
                  overflowY: 'auto',
                  fontFamily: 'JetBrains Mono, monospace',
                  fontSize: 12,
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 10,
                  boxShadow: 'inset 0 2px 10px rgba(0, 0, 0, 0.5)'
                }}
              >
                {wsLogs.length === 0 ? (
                  <div style={{ color: 'var(--text-tertiary)', textAlign: 'center', padding: '60px 0', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 10 }}>
                    <Terminal style={{ width: 28, height: 28, color: '#38bdf8', opacity: 0.6 }} />
                    <span>Listening for live WebSocket events... (Click "Send Ping" to trigger test frames)</span>
                  </div>
                ) : (
                  wsLogs.map(log => (
                    <div key={log.id} style={{ display: 'flex', flexDirection: 'column', gap: 4, paddingBottom: 8, borderBottom: '1px dashed rgba(255,255,255,0.08)' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                        <span style={{ color: 'var(--text-tertiary)', fontSize: 10 }}>[{log.time}]</span>
                        <span className={`badge ${log.type === 'PING_SENT' ? 'badge-info' : 'badge-success'}`} style={{ fontSize: 9, padding: '1px 6px' }}>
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
