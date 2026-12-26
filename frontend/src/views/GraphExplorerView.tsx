import React, { useState, useEffect, useRef } from 'react';
import ArchitectureGraph, { ArchitectureGraphRef } from '../components/graph/ArchitectureGraph';
import GraphControls from '../components/graph/GraphControls';
import NodeInspector from '../components/graph/NodeInspector';
import PathFinder from '../components/graph/PathFinder';
import useAppStore from '../store/useAppStore';
import useGraphStore from '../store/useGraphStore';
import { getGraphNodes } from '../api/graph';
import {
  getArchitectureMetrics,
  getArchitectureSmells,
  checkArchitectureLayers,
  ArchitectureMetrics,
  ArchitectureSmell,
  LayerCheckResponse,
} from '../api/architecture';
import { listRepositories } from '../api/repos';

const GraphExplorerView: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'system' | 'api' | 'call'>('system');
  const activeRepository = useAppStore((state) => state.activeRepository);
  const setActiveRepository = useAppStore((state) => state.setActiveRepository);
  const setRepositories = useAppStore((state) => state.setRepositories);
  const setActiveTabGlobal = useAppStore((state) => state.setActiveTab);
  const setSelectedImpactTarget = useAppStore((state) => state.setSelectedImpactTarget);
  const selectedGraphNodeId = useAppStore((state) => state.selectedGraphNodeId);
  const setSelectedGraphNodeId = useAppStore((state) => state.setSelectedGraphNodeId);

  const [graphNodes, setGraphNodes] = useState<any[]>([]);
  const [graphEdges, setGraphEdges] = useState<any[]>([]);
  const [totalNodes, setTotalNodes] = useState<number>(0);
  const [totalEdges, setTotalEdges] = useState<number>(0);
  const [truncated, setTruncated] = useState<boolean>(false);
  const [loadingMore, setLoadingMore] = useState<boolean>(false);
  const [selectedNode, setSelectedNode] = useState<any | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [layoutName, setLayoutName] = useState<string>('cose');
  const [pathMessage, setPathMessage] = useState<string | null>(null);
  const [actionToast, setActionToast] = useState<string | null>(null);

  const graphRef = useRef<ArchitectureGraphRef>(null);

  const showToast = (msg: string) => {
    setActionToast(msg);
    setTimeout(() => setActionToast(null), 2500);
  };

  // Initial load repositories if none active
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

  // Load graph nodes whenever activeRepository changes
  useEffect(() => {
    let isMounted = true;
    const currentRepoId = activeRepository?.id;
    if (!currentRepoId) {
      return;
    }

    setIsLoading(true);
    setSelectedNode(null);
    getGraphNodes(currentRepoId, { limit: 1000, offset: 0 })
      .then((res: any) => {
        if (!isMounted || activeRepository?.id !== currentRepoId) return;
        const nodesArr = Array.isArray(res?.nodes) ? res.nodes : [];
        const edgesArr = Array.isArray(res?.edges) ? res.edges : [];
        setGraphNodes(nodesArr);
        setGraphEdges(edgesArr);
        setTotalNodes(typeof res?.total_nodes === 'number' ? res.total_nodes : nodesArr.length);
        setTotalEdges(typeof res?.total_edges === 'number' ? res.total_edges : edgesArr.length);
        setTruncated(Boolean(res?.truncated));
        setSelectedNode(nodesArr.length > 0 ? nodesArr[0] : null);
        try {
          useGraphStore.getState().setNodesAndEdges(nodesArr, edgesArr);
        } catch {}
      })
      .catch(() => {
        if (!isMounted || activeRepository?.id !== currentRepoId) return;
        setGraphNodes([]);
        setGraphEdges([]);
        setTotalNodes(0);
        setTotalEdges(0);
        setTruncated(false);
        setSelectedNode(null);
        try {
          useGraphStore.getState().setNodesAndEdges([], []);
        } catch {}
      })
      .finally(() => {
        if (isMounted && activeRepository?.id === currentRepoId) setIsLoading(false);
      });

    return () => { isMounted = false; };
  }, [activeRepository?.id]);

  // Focus node requested from another view (e.g. Risk Analysis -> View in Graph)
  useEffect(() => {
    if (!selectedGraphNodeId || graphNodes.length === 0) return;
    const match = graphNodes.find((n) => n.id === selectedGraphNodeId || n.name === selectedGraphNodeId);
    if (match) {
      setSelectedNode(match);
      setTimeout(() => {
        graphRef.current?.focusNode(match.id);
      }, 200);
      setSelectedGraphNodeId('');
    }
  }, [selectedGraphNodeId, graphNodes, setSelectedGraphNodeId]);

  const handleLoadMore = async () => {
    const currentRepoId = activeRepository?.id;
    if (!currentRepoId || loadingMore || !truncated) return;
    setLoadingMore(true);
    try {
      const res: any = await getGraphNodes(currentRepoId, { limit: 1000, offset: graphNodes.length });
      const nextNodes = Array.isArray(res?.nodes) ? res.nodes : [];
      const nextEdges = Array.isArray(res?.edges) ? res.edges : [];
      const nodeMap = new Map<string, any>();
      [...graphNodes, ...nextNodes].forEach((n) => nodeMap.set(n.id, n));
      const edgeMap = new Map<string, any>();
      [...graphEdges, ...nextEdges].forEach((e) => edgeMap.set(e.id, e));
      const mergedNodes = Array.from(nodeMap.values());
      const mergedEdges = Array.from(edgeMap.values());
      setGraphNodes(mergedNodes);
      setGraphEdges(mergedEdges);
      setTotalNodes(typeof res?.total_nodes === 'number' ? res.total_nodes : mergedNodes.length);
      setTotalEdges(typeof res?.total_edges === 'number' ? res.total_edges : mergedEdges.length);
      setTruncated(Boolean(res?.truncated));
      try {
        useGraphStore.getState().setNodesAndEdges(mergedNodes, mergedEdges);
      } catch {}
    } catch {
      showToast('Failed to load additional graph nodes');
    } finally {
      setLoadingMore(false);
    }
  };

  // Filter based on active tab
  useEffect(() => {
    if (!graphRef.current) return;
    if (activeTab === 'api') {
      graphRef.current.filterNodes('api');
    } else if (activeTab === 'call') {
      graphRef.current.filterNodes('method');
    } else {
      graphRef.current.filterNodes('');
    }
  }, [activeTab]);

  const handleFindPath = (source: string, target: string) => {
    if (graphRef.current) {
      const found = graphRef.current.findShortestPath(source, target);
      if (!found) {
        setPathMessage(`No direct path found between "${source}" and "${target}"`);
        setTimeout(() => setPathMessage(null), 4000);
      } else {
        setPathMessage(null);
      }
    }
  };

  const handleRunImpact = (nodeTarget: string) => {
    setSelectedImpactTarget(nodeTarget);
    setActiveTabGlobal('impact-analysis');
  };

  const [isPathFinderOpen, setIsPathFinderOpen] = useState<boolean>(true);
  const [isFullScreen, setIsFullScreen] = useState<boolean>(false);
  const [selectedFilterType, setSelectedFilterType] = useState<string>('ALL');
  const [isArchPanelOpen, setIsArchPanelOpen] = useState<boolean>(false);
  const [archMetrics, setArchMetrics] = useState<ArchitectureMetrics | null>(null);
  const [archSmells, setArchSmells] = useState<ArchitectureSmell[]>([]);
  const [layerResult, setLayerResult] = useState<LayerCheckResponse | null>(null);
  const [checkingLayers, setCheckingLayers] = useState<boolean>(false);

  const handleRunLayerCheck = async () => {
    const currentRepoId = activeRepository?.id;
    if (!currentRepoId) return;
    setCheckingLayers(true);
    try {
      const res = await checkArchitectureLayers(currentRepoId);
      setLayerResult(res);
    } catch {
      setLayerResult(null);
    } finally {
      setCheckingLayers(false);
    }
  };

  useEffect(() => {
    setLayerResult(null);
  }, [activeRepository?.id]);

  useEffect(() => {
    let isMounted = true;
    const currentRepoId = activeRepository?.id;
    if (!currentRepoId || !isArchPanelOpen) return;

    Promise.all([
      getArchitectureMetrics(currentRepoId, 5).catch(() => null),
      getArchitectureSmells(currentRepoId).catch(() => null),
    ]).then(([metricsRes, smellsRes]) => {
      if (!isMounted || activeRepository?.id !== currentRepoId) return;
      setArchMetrics(metricsRes);
      setArchSmells(smellsRes?.smells || []);
    });

    return () => { isMounted = false; };
  }, [activeRepository?.id, isArchPanelOpen]);

  const handleFilterTypeChange = (type: string) => {
    setSelectedFilterType(type);
    if (graphRef.current) {
      if (type === 'ALL') {
        graphRef.current.filterNodes('');
      } else {
        graphRef.current.filterNodes(type);
      }
    }
  };

  useEffect(() => {
    const timer = setTimeout(() => {
      if (graphRef.current) {
        graphRef.current.resize();
      }
    }, 100);
    return () => clearTimeout(timer);
  }, [isFullScreen]);

  const handleResetLayout = () => {
    setSelectedFilterType('ALL');
    setPathMessage(null);
    if (graphRef.current) {
      graphRef.current.filterNodes('');
      graphRef.current.setLayout(layoutName);
      graphRef.current.fit();
    }
  };

  const containerStyle: React.CSSProperties = isFullScreen ? {
    position: 'fixed',
    inset: 0,
    zIndex: 1000,
    height: '100vh',
    width: '100vw',
    borderRadius: 0,
    background: 'var(--bg-deep)',
    display: 'flex',
    flexDirection: 'column'
  } : {
    flex: 1,
    height: '100%',
    minHeight: 0,
    width: '100%',
    display: 'flex',
    flexDirection: 'column',
    borderRadius: 14,
    border: '1px solid var(--glass-border)',
    background: 'var(--bg-base)',
    position: 'relative',
    overflow: 'hidden'
  };

  return (
    <div className="animate-fade-in" style={containerStyle}>
      {/* Top Controls Bar */}
      <div style={{
        background: 'var(--bg-base)',
        backdropFilter: 'blur(20px)',
        borderBottom: '1px solid var(--glass-border)',
        padding: '10px 20px',
        display: 'flex',
        flexWrap: 'wrap',
        gap: 10,
        alignItems: 'center',
        justifyContent: 'space-between',
        zIndex: 10
      }}>
        <div style={{ display: 'flex', gap: 6, background: 'var(--bg-deep)', padding: 4, borderRadius: 'var(--radius-md)', border: '1px solid var(--glass-border)' }}>
          {[
            { id: 'system', label: 'System Overview' },
            { id: 'api', label: 'API Map' },
            { id: 'call', label: 'Call Graph' },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id as any)}
              className={`filter-tab ${activeTab === tab.id ? 'active' : ''}`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {/* Fully Interactive Graph Controls */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <button
            onClick={() => setIsArchPanelOpen(!isArchPanelOpen)}
            className="btn-ghost"
            style={{ fontSize: 12, padding: '5px 10px' }}
          >
            {isArchPanelOpen ? 'Hide Health' : 'Arch Health'}
          </button>
          <button
            onClick={() => setIsPathFinderOpen(!isPathFinderOpen)}
            className="btn-ghost"
            style={{ fontSize: 12, padding: '5px 10px' }}
          >
            {isPathFinderOpen ? 'Hide Path Finder' : 'Show Path Finder'}
          </button>
          <GraphControls
            layout={layoutName}
            isFullScreen={isFullScreen}
            onMaximizeToggle={() => {
              setIsFullScreen(!isFullScreen);
              showToast(!isFullScreen ? 'Entered Fullscreen View' : 'Exited Fullscreen');
            }}
            selectedFilterType={selectedFilterType}
            onFilterTypeChange={(t) => {
              handleFilterTypeChange(t);
              showToast(`Filtered by ${t}`);
            }}
            onReset={() => {
              handleResetLayout();
              showToast('Reset Graph Layout & View');
            }}
            onLayoutChange={(l) => {
              setLayoutName(l);
              showToast(`Applied ${l} Layout`);
            }}
            onZoomIn={() => {
              graphRef.current?.zoomIn();
              showToast('Zoomed In (+35%)');
            }}
            onZoomOut={() => {
              graphRef.current?.zoomOut();
              showToast('Zoomed Out (-28%)');
            }}
            onFit={() => {
              graphRef.current?.fit();
              showToast('Centered & Fitted Canvas');
            }}
            onSearch={(term) => graphRef.current?.filterNodes(term)}
          />
        </div>
      </div>

      {/* Main Canvas Area */}
      <div style={{ flex: 1, position: 'relative', display: 'flex', overflow: 'hidden', background: 'var(--bg-deep)' }}>
        {/* Floating Action Toast Notification */}
        {actionToast && (
          <div style={{
            position: 'absolute',
            top: 20,
            left: '50%',
            transform: 'translateX(-50%)',
            zIndex: 300,
            background: 'var(--bg-surface-elevated)',
            backdropFilter: 'blur(20px)',
            WebkitBackdropFilter: 'blur(20px)',
            border: '1px solid var(--glass-border-hover)',
            boxShadow: 'var(--glass-shadow-lg)',
            borderRadius: 'var(--radius-full)',
            padding: '6px 16px',
            fontSize: 12,
            fontWeight: 600,
            color: 'var(--accent-hover)',
            display: 'flex',
            alignItems: 'center',
            gap: 8,
            pointerEvents: 'none'
          }} className="animate-fade-in">
            <span className="pulse-dot" style={{ width: 6, height: 6 }} />
            <span>{actionToast}</span>
          </div>
        )}

        {/* Truncation / Pagination Notice */}
        {truncated && (
          <div style={{
            position: 'absolute',
            top: actionToast ? 58 : 16,
            left: '50%',
            transform: 'translateX(-50%)',
            zIndex: 250,
            background: 'var(--bg-surface-elevated)',
            border: '1px solid rgba(251, 191, 36, 0.35)',
            borderRadius: 'var(--radius-full)',
            padding: '5px 12px',
            fontSize: 11,
            color: '#fde68a',
            display: 'flex',
            alignItems: 'center',
            gap: 10,
            boxShadow: 'var(--glass-shadow-lg)',
          }}>
            <span>
              Showing {graphNodes.length} of {totalNodes} nodes ({graphEdges.length}/{totalEdges} edges)
            </span>
            <button
              onClick={handleLoadMore}
              disabled={loadingMore}
              className="btn-ghost"
              style={{ fontSize: 11, padding: '2px 8px', color: '#38bdf8' }}
            >
              {loadingMore ? 'Loading...' : 'Load More'}
            </button>
          </div>
        )}

        {/* Left Floating PathFinder Panel */}
        {isPathFinderOpen && (
          <div style={{
            position: 'absolute',
            top: 16,
            left: 16,
            zIndex: 10,
            width: 'calc(100% - 32px)',
            maxWidth: 310,
            maxHeight: 'calc(100% - 32px)',
            overflowY: 'auto',
            background: 'var(--bg-surface)',
            backdropFilter: 'blur(24px)',
            border: '1px solid var(--glass-border-hover)',
            borderRadius: 'var(--radius-lg)',
            padding: 16,
            boxShadow: 'var(--glass-shadow-lg)'
          }}>
            <PathFinder availableNodes={graphNodes} onFindPath={handleFindPath} />
            {pathMessage && (
              <div style={{ marginTop: 8, padding: '6px 10px', borderRadius: 'var(--radius-sm)', background: 'rgba(239, 68, 68, 0.15)', border: '1px solid rgba(239, 68, 68, 0.3)', color: '#fca5a5', fontSize: 11 }}>
                {pathMessage}
              </div>
            )}
          </div>
        )}

        {/* Architecture Health Insights Drawer */}
        {isArchPanelOpen && (
          <div style={{
            position: 'absolute',
            bottom: 16,
            left: 16,
            zIndex: 12,
            width: 'calc(100% - 32px)',
            maxWidth: 340,
            maxHeight: '48%',
            overflowY: 'auto',
            background: 'var(--bg-surface)',
            backdropFilter: 'blur(24px)',
            border: '1px solid var(--glass-border-hover)',
            borderRadius: 'var(--radius-lg)',
            padding: 14,
            boxShadow: 'var(--glass-shadow-lg)',
            fontSize: 12,
          }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
              <strong style={{ color: 'var(--text-primary)' }}>Architecture Health</strong>
              <span style={{ color: 'var(--text-muted)', fontSize: 11 }}>
                {archMetrics ? `${archMetrics.communities.length} communities · ${archMetrics.cycle_groups.length} SCCs` : 'Loading...'}
              </span>
            </div>
            {archMetrics && archMetrics.top_central.length > 0 && (
              <div style={{ marginBottom: 10 }}>
                <div style={{ fontSize: 11, color: 'var(--text-tertiary)', marginBottom: 4 }}>Top Central Symbols</div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                  {archMetrics.top_central.map((node) => (
                    <div key={node.id} style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--text-secondary)' }}>
                      <span style={{ fontFamily: 'JetBrains Mono, monospace', fontSize: 11 }}>{node.name}</span>
                      <span style={{ fontSize: 11, color: 'var(--accent-hover)' }}>{node.value.toFixed(2)}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
            <div>
              <div style={{ fontSize: 11, color: 'var(--text-tertiary)', marginBottom: 4 }}>
                Detected Smells ({archSmells.length})
              </div>
              {archSmells.length === 0 ? (
                <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>No architecture smells detected.</div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                  {archSmells.slice(0, 6).map((smell, i) => (
                    <div key={`${smell.node_id}-${i}`} style={{ padding: '6px 8px', borderRadius: 8, border: '1px solid var(--glass-border)', background: 'rgba(15, 23, 42, 0.4)' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 2 }}>
                        <span style={{ fontWeight: 600, color: 'var(--text-primary)', fontSize: 11 }}>{smell.smell_type}</span>
                        <span style={{ fontSize: 10, color: smell.severity === 'HIGH' ? '#fca5a5' : '#fde68a' }}>{smell.severity}</span>
                      </div>
                      <div style={{ fontSize: 11, color: 'var(--text-tertiary)' }}>{smell.name}</div>
                    </div>
                  ))}
                </div>
              )}
            </div>
            <div style={{ marginTop: 10, paddingTop: 10, borderTop: '1px solid var(--glass-border)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                <span style={{ fontSize: 11, color: 'var(--text-tertiary)' }}>Layer Boundary Check</span>
                <button
                  onClick={handleRunLayerCheck}
                  disabled={checkingLayers || !activeRepository?.id}
                  className="btn-ghost"
                  style={{ fontSize: 11, padding: '3px 8px' }}
                >
                  {checkingLayers ? 'Checking...' : 'Run Check'}
                </button>
              </div>
              {layerResult && (
                layerResult.total_violations === 0 ? (
                  <div style={{ fontSize: 11, color: '#34d399' }}>No layer violations detected.</div>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                    <div style={{ fontSize: 11, color: '#fca5a5', fontWeight: 600 }}>
                      {layerResult.total_violations} violation(s) found
                    </div>
                    {layerResult.violations.slice(0, 4).map((v, idx) => (
                      <div key={idx} style={{ fontSize: 10, color: 'var(--text-secondary)', padding: '4px 6px', borderRadius: 6, background: 'rgba(239, 68, 68, 0.1)', border: '1px solid rgba(239, 68, 68, 0.25)' }}>
                        <strong>{v.source_layer} → {v.target_layer}</strong>: {v.source_node}
                      </div>
                    ))}
                  </div>
                )
              )}
            </div>
          </div>
        )}

        {/* Center Graph Canvas */}
        <div style={{ flex: 1, height: '100%', width: '100%', position: 'relative' }}>
          {isLoading ? (
            <div style={{ height: '100%', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', color: 'var(--text-muted)', gap: 12 }}>
              <div className="pulse-dot" style={{ width: 14, height: 14 }} />
              <span style={{ fontSize: 14, fontWeight: 500 }}>Loading AST Architecture Graph...</span>
            </div>
          ) : (
            <ArchitectureGraph
              ref={graphRef}
              nodes={graphNodes}
              edges={graphEdges}
              layoutName={layoutName}
              onNodeSelect={(node) => setSelectedNode(node)}
            />
          )}
        </div>

        {/* Right Floating NodeInspector Panel */}
        {selectedNode && (
          <div style={{
            position: 'absolute',
            top: 16,
            right: 16,
            bottom: 16,
            zIndex: 10,
            width: 'calc(100% - 32px)',
            maxWidth: 350,
            background: 'var(--bg-surface)',
            backdropFilter: 'blur(24px)',
            border: '1px solid var(--glass-border-hover)',
            borderRadius: 'var(--radius-lg)',
            display: 'flex',
            flexDirection: 'column',
            overflow: 'hidden',
            boxShadow: 'var(--glass-shadow-lg)'
          }}>
            <NodeInspector 
              node={selectedNode} 
              onClose={() => setSelectedNode(null)} 
              onRunImpact={handleRunImpact}
              onSelectRelatedNode={(relatedId) => {
                const targetNode = graphNodes.find(n => n.id === relatedId || n.name === relatedId);
                if (targetNode) {
                  setSelectedNode(targetNode);
                }
              }}
            />
          </div>
        )}
      </div>
    </div>
  );
};

export default GraphExplorerView;


