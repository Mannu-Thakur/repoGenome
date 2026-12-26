import { apiFetch } from './client';
import { RiskFinding, RiskSummary } from '../types';

export interface RiskQueryFilters {
  severity?: string;
  finding_type?: string;
  limit?: number;
  offset?: number;
}

export const getRisks = (repoId: string, filters?: RiskQueryFilters) => {
  const params = new URLSearchParams();
  if (filters?.severity && filters.severity !== 'ALL') {
    params.set('severity', filters.severity);
  }
  if (filters?.finding_type && filters.finding_type !== 'ALL') {
    params.set('finding_type', filters.finding_type);
  }
  if (typeof filters?.limit === 'number') {
    params.set('limit', String(filters.limit));
  }
  if (typeof filters?.offset === 'number') {
    params.set('offset', String(filters.offset));
  }
  const qs = params.toString();
  return apiFetch<RiskFinding[]>(`/repositories/${repoId}/risks${qs ? `?${qs}` : ''}`);
};

export const getRiskSummary = (repoId: string) => 
  apiFetch<RiskSummary>(`/repositories/${repoId}/risks/summary`);
