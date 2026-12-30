import { useEffect, useRef, useImperativeHandle, forwardRef } from 'react';
import cytoscape from 'cytoscape';
// @ts-ignore
import dagre from 'cytoscape-dagre';
import useAppStore from '../../store/useAppStore';

try {
  cytoscape.use(dagre);
} catch {
  // ignore duplicate registration
}

export interface NodeData {
  id: string;
  label: string;
  name: string;
  type: string;
  filePath?: string;
  isApiHandler?: boolean;
  isDatabaseEntity?: boolean;
  incoming?: any[];
  outgoing?: any[];
}

export function matchesNode(node: NodeData, kind: string, query: string): boolean {
  const type = node.type.toLowerCase();
  const matchesKind = kind === 'ALL' || type === kind ||
    (kind === 'function' && type === 'method') ||
    (kind === 'api' && node.isApiHandler) ||
    (kind === 'database' && node.isDatabaseEntity);
  return Boolean(matchesKind && [node.name, type, node.filePath].some(
    field => field?.toLowerCase().includes(query)
  ));
}

export interface EdgeData {
  id: string;
  source: string;
  target: string;
  type: string;
}

export interface ArchitectureGraphRef {
  zoomIn: () => void;
  zoomOut: () => void;
  fit: () => void;
  resize: () => void;
  setLayout: (layoutName: string) => void;
  filterNodes: (searchTerm: string, kind?: string) => void;
  findShortestPath: (sourceNameOrId: string, targetNameOrId: string) => boolean;
  focusNode: (nodeIdOrName: string) => boolean;
}

interface ArchitectureGraphProps {
  nodes: NodeData[];
  edges: EdgeData[];
  layoutName?: string;
  onNodeSelect?: (node: NodeData) => void;
}

export const ArchitectureGraph = forwardRef<ArchitectureGraphRef, ArchitectureGraphProps>(({ 
  nodes, 
  edges, 
  layoutName = 'cose',
  onNodeSelect 
}, ref) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const cyRef = useRef<cytoscape.Core | null>(null);
  const layoutRef = useRef<cytoscape.Layouts | null>(null);
  const applyLayout = (cy: cytoscape.Core, layout: string) => {
    layoutRef.current?.stop();
    layoutRef.current = cy.layout({ name: layout === 'fcose' ? 'cose' : layout, animate: cy.nodes().length <= 300, numIter: 250, padding: 40 } as any);
    layoutRef.current.run();
  };
  const themeMode = useAppStore((state) => state.themeMode);

  useImperativeHandle(ref, () => ({
    zoomIn: () => {
      if (cyRef.current) {
        const currentZoom = cyRef.current.zoom();
        cyRef.current.animate({
          zoom: {
            level: Math.min(currentZoom * 1.35, 4.0),
            renderedPosition: { x: cyRef.current.width() / 2, y: cyRef.current.height() / 2 }
          },
          duration: 200
        } as any);
      }
    },
    zoomOut: () => {
      if (cyRef.current) {
        const currentZoom = cyRef.current.zoom();
        cyRef.current.animate({
          zoom: {
            level: Math.max(currentZoom * 0.72, 0.01),
            renderedPosition: { x: cyRef.current.width() / 2, y: cyRef.current.height() / 2 }
          },
          duration: 200
        } as any);
      }
    },
    fit: () => {
      if (cyRef.current) {
        cyRef.current.fit(cyRef.current.elements(), 40);
        cyRef.current.center();
      }
    },
    resize: () => {
      if (cyRef.current) {
        cyRef.current.resize();
        cyRef.current.fit(cyRef.current.elements(), 40);
      }
    },
    setLayout: (newLayout: string) => {
      if (cyRef.current) {
        applyLayout(cyRef.current, newLayout);
      }
    },
    filterNodes: (term: string, kind = 'ALL') => {
      const cy = cyRef.current;
      if (!cy) return;
      const query = term.trim().toLowerCase();
      cy.batch(() => {
        cy.nodes().removeStyle('opacity border-width border-color');
        cy.edges().removeStyle('opacity line-color target-arrow-color width');
        if (!query && kind === 'ALL') return;
        cy.elements().style('opacity', 0.12);
        cy.nodes().each(node => {
          if (matchesNode(node.data(), kind, query)) {
            node.style('opacity', 1);
            node.connectedEdges().style('opacity', 0.9);
          }
        });
      });
    },
    findShortestPath: (sourceNameOrId: string, targetNameOrId: string) => {
      if (!cyRef.current) return false;
      const cy = cyRef.current;
      
      const srcLower = sourceNameOrId.toLowerCase().trim();
      const tgtLower = targetNameOrId.toLowerCase().trim();
      
      if (!srcLower || !tgtLower) return false;
      const resolve = (key: string) => {
        const byId = cy.nodes().filter(n => n.id().toLowerCase() === key);
        if (byId.length) return byId;
        const exact = cy.nodes().filter(n => String(n.data('name') || '').toLowerCase() === key);
        return exact.length ? exact : cy.nodes().filter(n => String(n.data('name') || '').toLowerCase().includes(key));
      };
      const sourceMatches = resolve(srcLower);
      const targetMatches = resolve(tgtLower);
      if (sourceMatches.length !== 1 || targetMatches.length !== 1) return false;
      const sourceNode = sourceMatches.first();
      const targetNode = targetMatches.first();

      if (!sourceNode || sourceNode.length === 0 || !targetNode || targetNode.length === 0) {
        return false;
      }

      const dijkstra = cy.elements().dijkstra({
        root: sourceNode as any,
        directed: true
      });
      
      if (!Number.isFinite(dijkstra.distanceTo(targetNode as any))) return false;
      const path = dijkstra.pathTo(targetNode as any);

      cy.batch(() => {
        cy.elements().style('opacity', 0.12);
        if (path && path.length > 0) {
          path.style('opacity', 1);
          path.nodes().style('border-width', 4).style('border-color', '#0284c7');
          path.edges().style('line-color', '#ec4899').style('target-arrow-color', '#ec4899').style('width', 3);
          cy.animate({
            fit: { eles: path, padding: 80 },
            duration: 400
          } as any);
        }
      });

      return path && path.length > 0;
    },
    focusNode: (nodeIdOrName: string) => {
      if (!cyRef.current) return false;
      const cy = cyRef.current;
      const targetKey = nodeIdOrName.toLowerCase().trim();
      const matched = cy.nodes().filter(
        (n) => n.id().toLowerCase() === targetKey || (n.data('name') || '').toLowerCase() === targetKey
      ).first();
      if (!matched || matched.length === 0) return false;
      cy.elements().unselect().style('opacity', 0.25);
      const neighborhood = matched.closedNeighborhood();
      neighborhood.style('opacity', 1);
      matched.select();
      cy.animate({
        fit: { eles: neighborhood, padding: 80 },
        duration: 350,
      } as any);
      return true;
    }
  }));

  useEffect(() => {
    if (!containerRef.current || !nodes || nodes.length === 0) return;

    const isLight = themeMode === 'light';

    const formattedNodes = nodes.map(n => ({
      data: {
        ...n,
        name: n.name || n.label || n.id,
        type: n.type || 'Service'
      }
    }));

    const formattedEdges = edges.map((e, idx) => ({
      data: {
        id: e.id || `edge_${idx}`,
        source: e.source,
        target: e.target,
        type: e.type || 'calls'
      }
    }));

    const cy = cytoscape({
      container: containerRef.current,
      elements: {
        nodes: formattedNodes,
        edges: formattedEdges
      },
      style: [
        {
          selector: 'node',
          style: {
            'label': 'data(name)',
            'text-valign': 'center',
            'text-halign': 'center',
            'font-family': 'Inter, system-ui, -apple-system, sans-serif',
            'font-weight': 'bold',
            'font-size': '11px',
            'color': isLight ? '#0f172a' : '#f8fafc',
            'text-outline-width': 0,
            'background-color': (ele: any) => {
              const type = (ele.data('type') || '').toLowerCase();
              if (isLight) {
                if (type.includes('api') || type.includes('route') || type.includes('endpoint')) return '#e4e4e7';
                if (type.includes('service')) return '#f4f4f5';
                if (type.includes('function') || type.includes('method')) return '#d1fae5';
                if (type.includes('database') || type.includes('db') || type.includes('entity') || type.includes('table')) return '#f3e8ff';
                return '#ffffff';
              } else {
                if (type.includes('api') || type.includes('route') || type.includes('endpoint')) return '#52585c';
                if (type.includes('service')) return '#404548';
                if (type.includes('function') || type.includes('method')) return '#262a2b';
                if (type.includes('database') || type.includes('db') || type.includes('entity') || type.includes('table')) return '#404548';
                if (type.includes('util') || type.includes('helper')) return '#52585c';
                return '#404548';
              }
            },
            'width': (ele: any) => {
              const name = String(ele.data('name') || '');
              return Math.max(70, Math.min(name.length * 8 + 24, 160));
            },
            'height': '36px',
            'border-width': 1.5,
            'border-color': (ele: any) => {
              const type = (ele.data('type') || '').toLowerCase();
              if (isLight) {
                if (type.includes('api') || type.includes('route') || type.includes('endpoint')) return '#52525b';
                if (type.includes('service')) return '#71717a';
                if (type.includes('function') || type.includes('method')) return '#10b981';
                if (type.includes('database') || type.includes('db') || type.includes('entity') || type.includes('table')) return '#a855f7';
                return '#94a3b8';
              } else {
                if (type.includes('api') || type.includes('route') || type.includes('endpoint')) return '#ffffff';
                if (type.includes('service')) return '#52585c';
                if (type.includes('function') || type.includes('method')) return '#10b981';
                if (type.includes('database') || type.includes('db') || type.includes('entity') || type.includes('table')) return '#a78bfa';
                return '#52585c';
              }
            },
            'shape': 'round-rectangle'
          }
        },
        {
          selector: 'edge',
          style: {
            'width': 1.5,
            'line-color': isLight ? 'rgba(82, 82, 91, 0.4)' : 'rgba(113, 113, 122, 0.4)',
            'target-arrow-color': isLight ? '#52525b' : '#71717a',
            'target-arrow-shape': 'triangle',
            'curve-style': 'bezier',
            'label': 'data(type)',
            'font-size': '9px',
            'min-zoomed-font-size': 6,
            'font-family': 'JetBrains Mono, monospace',
            'text-rotation': 'autorotate',
            'text-margin-y': -7,
            'color': isLight ? '#27272a' : '#a1a1aa'
          }
        },
        {
          selector: ':selected',
          style: {
            'border-width': 2.5,
            'border-color': isLight ? '#09090b' : '#ffffff'
          }
        }
      ],
      minZoom: 0.01,
      layout: { name: 'preset' }
    });

    cy.on('tap', 'node', (evt) => {
      const node = evt.target;
      if (onNodeSelect) {
        onNodeSelect(node.data());
      }
    });

    cyRef.current = cy;

    const handleResize = () => {
      if (cyRef.current) {
        cyRef.current.resize();
        cyRef.current.fit();
      }
    };
    window.addEventListener('resize', handleResize);

    return () => {
      window.removeEventListener('resize', handleResize);
      layoutRef.current?.stop();
      layoutRef.current = null;
      if (cyRef.current) {
        try {
          cyRef.current.destroy();
        } catch {
          // ignore unmount destroy error
        }
        cyRef.current = null;
      }
    };
  }, [nodes, edges, themeMode]);

  useEffect(() => {
    if (cyRef.current) applyLayout(cyRef.current, layoutName);
  }, [layoutName, nodes, edges, themeMode]);

  return <div ref={containerRef} style={{ width: '100%', height: '100%', background: 'transparent' }} />;
});

ArchitectureGraph.displayName = 'ArchitectureGraph';

export default ArchitectureGraph;
