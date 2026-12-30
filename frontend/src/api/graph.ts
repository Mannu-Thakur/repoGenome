import { apiFetch } from './client';
import { GraphSummary, GraphNode, GraphEdge } from '../types';

export const getGraphSummary = (repoId: string) => 
  apiFetch<GraphSummary>(`/repositories/${repoId}/graph/summary`);

export interface GraphNodesResponse {
  version_id?: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
  total_nodes?: number;
  total_edges?: number;
  truncated?: boolean;
}

export const getGraphNodes = (repoId: string, filters?: { limit?: number; offset?: number; includePrevious?: boolean; versionId?: string; focusId?: string }) => {
  const params = new URLSearchParams();
  if (typeof filters?.limit === 'number') params.set('limit', String(filters.limit));
  if (typeof filters?.offset === 'number') params.set('offset', String(filters.offset));
  if (filters?.includePrevious) params.set('include_previous', 'true');
  if (filters?.versionId) params.set('version_id', filters.versionId);
  if (filters?.focusId) params.set('focus_id', filters.focusId);
  const qs = params.toString();
  return apiFetch<GraphNodesResponse>(`/repositories/${repoId}/graph/nodes${qs ? `?${qs}` : ''}`);
};

export const getDependencies = (repoId: string, symbolId?: string) => {
  const query = symbolId ? `?symbol_id=${symbolId}` : '';
  return apiFetch<any>(`/repositories/${repoId}/dependencies${query}`);
};

export const getCycles = (repoId: string) => 
  apiFetch<any>(`/repositories/${repoId}/cycles`);
