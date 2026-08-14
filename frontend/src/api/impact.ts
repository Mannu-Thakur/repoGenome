import { apiFetch } from './client';
import { ImpactResult } from '../types';

export const runImpactAnalysis = (repoId: string, data: any) => 
  apiFetch<ImpactResult>(`/repositories/${repoId}/impact-analysis`, {
    method: 'POST',
    body: JSON.stringify(data)
  });
