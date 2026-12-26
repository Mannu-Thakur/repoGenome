import { apiFetch } from './client';

export interface GitCommitItem {
  sha: string;
  short_sha: string;
  author_name: string;
  author_email: string;
  timestamp: string;
  message: string;
  files_changed: string[];
  insertions: number;
  deletions: number;
  is_merge: boolean;
}

export interface GitHotspotItem {
  file_path: string;
  commit_count: number;
  author_count: number;
  primary_author: string | null;
  primary_author_pct: number;
  bug_fix_commit_count: number;
}

export const getCommits = (repoId: string, maxCount = 30) =>
  apiFetch<GitCommitItem[]>(`/repositories/${repoId}/git/commits?max_count=${maxCount}`);

export const getHotspots = (repoId: string, days = 90) =>
  apiFetch<GitHotspotItem[]>(`/repositories/${repoId}/git/hotspots?days=${days}`);
