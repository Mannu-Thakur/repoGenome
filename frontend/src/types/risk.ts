export enum RiskLevel {
  LOW = 'LOW',
  MEDIUM = 'MEDIUM',
  HIGH = 'HIGH',
  CRITICAL = 'CRITICAL'
}

export enum FindingType {
  SECURITY = 'SECURITY',
  MAINTAINABILITY = 'MAINTAINABILITY',
  RELIABILITY = 'RELIABILITY',
  PERFORMANCE = 'PERFORMANCE'
}

export interface RiskFinding {
  id: string;
  type: FindingType;
  level: RiskLevel;
  title: string;
  description: string;
  location: {
    file: string;
    line?: number;
    symbol?: string;
  };
  recommendation: string;
}

export interface RiskSummary {
  totalCount: number;
  byLevel: Record<RiskLevel, number>;
  byType: Record<FindingType, number>;
  score: number;
}
