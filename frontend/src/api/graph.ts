import { apiFetch } from './client';
import { GraphSummary, GraphNode, GraphEdge } from '../types';

export const getGraphSummary = (repoId: string) => 
  apiFetch<GraphSummary>(`/repositories/${repoId}/graph/summary`);

export const getGraphNodes = (repoId: string, filters?: any) => {
  const query = filters ? `?${new URLSearchParams(filters).toString()}` : '';
  return apiFetch<{nodes: GraphNode[], edges: GraphEdge[]}>(`/repositories/${repoId}/graph/nodes${query}`);
};

export const getDependencies = (repoId: string, symbolId?: string) => {
  const query = symbolId ? `?symbol_id=${symbolId}` : '';
  return apiFetch<any>(`/repositories/${repoId}/dependencies${query}`);
};

export const getCycles = (repoId: string) => 
  apiFetch<any>(`/repositories/${repoId}/cycles`);
