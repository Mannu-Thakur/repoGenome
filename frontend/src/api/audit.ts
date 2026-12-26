import { apiFetch } from './client';

export interface AuditEventItem {
  id: string;
  action: string;
  resource_type: string | null;
  resource_id: string | null;
  user_id: string | null;
  organization_id: string | null;
  metadata: Record<string, any>;
  result: string;
  created_at: string | null;
}

export const listAuditEvents = (params?: { organization_id?: string; action?: string; limit?: number }) => {
  const qs = new URLSearchParams();
  if (params?.organization_id) qs.set('organization_id', params.organization_id);
  if (params?.action) qs.set('action', params.action);
  if (params?.limit) qs.set('limit', String(params.limit));
  const suffix = qs.toString() ? `?${qs.toString()}` : '';
  return apiFetch<AuditEventItem[]>(`/audit${suffix}`);
};
