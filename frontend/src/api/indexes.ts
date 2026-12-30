import { apiFetch } from './client';

export interface BackendIndexJob {
  job_id: string;
  id: string;
  repository_id: string;
  job_type: string;
  status: string;
  trigger: string;
  commit_sha?: string | null;
  progress: number;
  current_stage?: string | null;
  files_total?: number;
  files_processed?: number;
  symbols_extracted?: number;
  graph_nodes_created?: number;
  graph_edges_created?: number;
  error_code?: string | null;
  error_message?: string | null;
  created_at?: string | null;
  started_at?: string | null;
  completed_at?: string | null;
}

export const isJobActive = (status?: string) =>
  ['queued', 'cloning', 'parsing', 'analyzing', 'building_graph', 'analyzing_risks',
    'building_index', 'running', 'pending', 'in_progress', 'indexing'].includes(
    (status || '').toLowerCase()
  );

export const triggerIndex = (repoId: string) =>
  apiFetch<BackendIndexJob>(`/repositories/${repoId}/indexes`, {
    method: 'POST'
  });

export const listIndexes = (repoId: string, limit = 50) =>
  apiFetch<BackendIndexJob[]>(`/repositories/${repoId}/indexes?limit=${limit}`);

export const getJob = (jobId: string) =>
  apiFetch<BackendIndexJob>(`/jobs/${jobId}`);

export const cancelJob = (jobId: string) =>
  apiFetch<BackendIndexJob>(`/jobs/${jobId}/cancel`, {
    method: 'POST'
  });
