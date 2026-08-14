import { apiFetch } from './client';
import { Repository } from '../types';

export const listRepositories = () => 
  apiFetch<Repository[]>('/repositories');

export const createRepository = (data: Partial<Repository> & Record<string, any>) => 
  apiFetch<Repository>('/repositories', {
    method: 'POST',
    body: JSON.stringify(data)
  });

export const getRepository = (id: string) => 
  apiFetch<Repository>(`/repositories/${id}`);

export const deleteRepository = (id: string) => 
  apiFetch<void>(`/repositories/${id}`, { method: 'DELETE' });

export const getRepositoryMetrics = (id: string) => 
  apiFetch<any>(`/repositories/${id}/metrics`);
