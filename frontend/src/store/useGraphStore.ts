import { create } from 'zustand';
import { GraphNode, GraphEdge, NodeLabel } from '../types';

interface GraphFilters {
  nodeLabels: NodeLabel[];
  minConfidence: number;
}

interface GraphState {
  nodes: GraphNode[];
  edges: GraphEdge[];
  selectedNode: string | null;
  hoveredNode: string | null;
  filters: GraphFilters;
  searchQuery: string;
  pathSource: string | null;
  pathTarget: string | null;
  
  setNodesAndEdges: (nodes: GraphNode[], edges: GraphEdge[]) => void;
  setSelectedNode: (id: string | null) => void;
  setHoveredNode: (id: string | null) => void;
  setFilters: (filters: Partial<GraphFilters>) => void;
  setSearchQuery: (query: string) => void;
  setPathSource: (id: string | null) => void;
  setPathTarget: (id: string | null) => void;
}

export const useGraphStore = create<GraphState>((set) => ({
  nodes: [],
  edges: [],
  selectedNode: null,
  hoveredNode: null,
  filters: {
    nodeLabels: [],
    minConfidence: 0
  },
  searchQuery: '',
  pathSource: null,
  pathTarget: null,

  setNodesAndEdges: (nodes, edges) => set({ nodes, edges }),
  setSelectedNode: (id) => set({ selectedNode: id }),
  setHoveredNode: (id) => set({ hoveredNode: id }),
  setFilters: (filters) => set((state) => ({
    filters: {
      ...state.filters,
      ...filters,
      nodeLabels: filters.nodeLabels ? [...filters.nodeLabels] : state.filters.nodeLabels
    }
  })),
  setSearchQuery: (query) => set({ searchQuery: query }),
  setPathSource: (id) => set({ pathSource: id }),
  setPathTarget: (id) => set({ pathTarget: id })
}));

export default useGraphStore;

