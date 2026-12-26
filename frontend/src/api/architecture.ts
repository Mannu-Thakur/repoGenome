import { apiFetch } from './client';

export interface ArchitectureMetricNode {
  id: string;
  name: string;
  file_path: string;
  value: number;
  betweenness?: number;
}

export interface ArchitectureCommunity {
  id: number;
  size: number;
  members: string[];
}

export interface ArchitectureMetrics {
  repository_id: string;
  node_count: number;
  edge_count: number;
  cycle_groups: string[][];
  communities: ArchitectureCommunity[];
  top_central: ArchitectureMetricNode[];
  top_fan_in: ArchitectureMetricNode[];
  top_fan_out: ArchitectureMetricNode[];
}

export interface ArchitectureSmell {
  smell_type: string;
  node_id: string;
  name: string;
  file_path: string;
  severity: string;
  description: string;
}

export interface ArchitectureSmellsResponse {
  repository_id: string;
  total: number;
  smells: ArchitectureSmell[];
}

export interface LayerViolation {
  source_layer: string;
  target_layer: string;
  source_node: string;
  target_node: string;
  description: string;
}

export interface LayerCheckResponse {
  repository_id: string;
  layer_config: Record<string, string[]>;
  total_violations: number;
  violations: LayerViolation[];
}

export const getArchitectureMetrics = (repoId: string, topN = 10) =>
  apiFetch<ArchitectureMetrics>(`/repositories/${repoId}/architecture/metrics?top_n=${topN}`);

export const getArchitectureSmells = (repoId: string) =>
  apiFetch<ArchitectureSmellsResponse>(`/repositories/${repoId}/architecture/smells`);

export const checkArchitectureLayers = (repoId: string, layerConfig?: Record<string, string[]>) =>
  apiFetch<LayerCheckResponse>(`/repositories/${repoId}/architecture/layer-check`, {
    method: 'POST',
    body: JSON.stringify({ layer_config: layerConfig ?? null }),
  });
