import { apiFetch } from './client';
import { RiskFinding, RiskSummary } from '../types';

export const getRisks = (repoId: string, filters?: any) => {
  const query = filters ? `?${new URLSearchParams(filters).toString()}` : '';
  return apiFetch<RiskFinding[]>(`/repositories/${repoId}/risks${query}`);
};

export const getRiskSummary = (repoId: string) => 
  apiFetch<RiskSummary>(`/repositories/${repoId}/risks/summary`);
