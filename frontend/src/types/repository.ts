export interface Repository {
  id: string;
  name: string;
  project_id?: string | null;
  url?: string;
  source_url?: string;
  branch?: string | null;
  source_type?: string | null;
  createdAt?: string;
  created_at?: string;
  updatedAt?: string;
  updated_at?: string;
  stats?: {
    last_indexed_at?: string | null;
    files?: number;
    symbols?: number;
    apis?: number;
    risks?: number;
  };
}

export interface RepositoryVersion {
  id: string;
  repositoryId: string;
  commitHash: string;
  commitMessage: string;
  author: string;
  timestamp: string;
}

export enum JobType {
  FULL_INDEX = 'FULL_INDEX',
  INCREMENTAL_INDEX = 'INCREMENTAL_INDEX',
  IMPACT_ANALYSIS = 'IMPACT_ANALYSIS',
  RISK_ASSESSMENT = 'RISK_ASSESSMENT'
}

export enum JobStatus {
  PENDING = 'PENDING',
  RUNNING = 'RUNNING',
  COMPLETED = 'COMPLETED',
  FAILED = 'FAILED',
  CANCELLED = 'CANCELLED'
}

export enum JobTrigger {
  MANUAL = 'MANUAL',
  WEBHOOK = 'WEBHOOK',
  SCHEDULED = 'SCHEDULED'
}

export interface IndexStage {
  id: string;
  jobId: string;
  name: string;
  project_id?: string | null;
  status: JobStatus;
  progress: number;
  message?: string;
  startedAt?: string;
  completedAt?: string;
}

export interface IndexJob {
  id: string;
  repositoryId?: string;
  repo_id?: string;
  type?: JobType | string;
  status: JobStatus | string;
  trigger?: JobTrigger | string;
  stages?: IndexStage[];
  progress?: number;
  current_step?: string;
  error?: string;
  createdAt?: string;
  startedAt?: string;
  completedAt?: string;
}

