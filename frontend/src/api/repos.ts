import { apiFetch } from './client';
import { Repository } from '../types';

export const listRepositories = () =>
  apiFetch<Repository[]>('/repositories');

export const createRepository = (data: Partial<Repository> & Record<string, any>) =>
  apiFetch<Repository>('/repositories', {
    method: 'POST',
    body: JSON.stringify(data)
  });

export const uploadRepositoryArchive = (
  file: File,
  name?: string,
  branch?: string,
  projectId?: string
) => {
  const formData = new FormData();
  formData.append('file', file);
  if (name) formData.append('name', name);
  if (branch) formData.append('branch', branch);
  if (projectId) formData.append('project_id', projectId);
  return apiFetch<Repository>('/repositories/upload', {
    method: 'POST',
    body: formData
  });
};

export const getRepository = (id: string) =>
  apiFetch<Repository>(`/repositories/${id}`);

export const deleteRepository = (id: string) =>
  apiFetch<void>(`/repositories/${id}`, { method: 'DELETE' });

export const getRepositoryMetrics = (id: string) =>
  apiFetch<any>(`/repositories/${id}/metrics`);
