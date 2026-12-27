import { apiFetch } from './client';

export interface AuthUser {
  id: string;
  email: string;
  full_name: string | null;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface ApiKeyItem {
  id: string;
  name: string;
  created_at: string;
}

export interface CreatedApiKey {
  id: string;
  raw_key: string;
}

export interface OrganizationItem {
  id: string;
  name: string;
  slug: string;
  role?: string;
  member_count?: number;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface OrgMemberItem {
  user_id: string;
  email: string;
  full_name: string | null;
  role: string;
  joined_at?: string | null;
}

export interface ProjectItem {
  id: string;
  organization_id: string;
  name: string;
  description?: string | null;
  created_at?: string | null;
  updated_at?: string | null;
}

export const registerUser = (data: { email: string; password: string; full_name: string }) =>
  apiFetch<AuthUser>('/auth/register', {
    method: 'POST',
    body: JSON.stringify(data)
  });

export const loginUser = (data: { email: string; password: string }) =>
  apiFetch<TokenResponse>('/auth/login', {
    method: 'POST',
    body: JSON.stringify(data)
  });

export const logoutUser = (refresh_token: string) =>
  apiFetch<{ message: string }>('/auth/logout', {
    method: 'POST',
    body: JSON.stringify({ refresh_token })
  });

export const getMe = () =>
  apiFetch<AuthUser>('/users/me');

export const updateProfile = (data: { full_name: string }) =>
  apiFetch<AuthUser>('/users/me', {
    method: 'PATCH',
    body: JSON.stringify(data)
  });

export const listApiKeys = () =>
  apiFetch<ApiKeyItem[]>('/users/me/api-keys');

export const createApiKey = () =>
  apiFetch<CreatedApiKey>('/users/me/api-keys', {
    method: 'POST'
  });

export const revokeApiKey = (keyId: string) =>
  apiFetch<{ message: string }>(`/users/me/api-keys/${encodeURIComponent(keyId)}`, {
    method: 'DELETE'
  });

export const listOrganizations = () =>
  apiFetch<OrganizationItem[]>('/organizations');

export const createOrganization = (data: { name: string; slug?: string }) =>
  apiFetch<OrganizationItem>('/organizations', {
    method: 'POST',
    body: JSON.stringify(data)
  });

export const listOrgMembers = (orgId: string) =>
  apiFetch<OrgMemberItem[]>(`/organizations/${encodeURIComponent(orgId)}/members`);

export const inviteOrgMember = (orgId: string, data: { email: string; role: string }) =>
  apiFetch<OrgMemberItem & { message: string }>(`/organizations/${encodeURIComponent(orgId)}/members`, {
    method: 'POST',
    body: JSON.stringify(data)
  });

export const removeOrgMember = (orgId: string, userId: string) =>
  apiFetch<{ message: string }>(`/organizations/${encodeURIComponent(orgId)}/members/${encodeURIComponent(userId)}`, {
    method: 'DELETE'
  });

export const listOrgProjects = (orgId: string) =>
  apiFetch<ProjectItem[]>(`/organizations/${encodeURIComponent(orgId)}/projects`);

export const createOrgProject = (orgId: string, data: { name: string; description?: string }) =>
  apiFetch<ProjectItem>(`/organizations/${encodeURIComponent(orgId)}/projects`, {
    method: 'POST',
    body: JSON.stringify(data)
  });

export const deleteOrgProject = (orgId: string, projectId: string) =>
  apiFetch<{ message: string }>(`/organizations/${encodeURIComponent(orgId)}/projects/${encodeURIComponent(projectId)}`, {
    method: 'DELETE'
  });
