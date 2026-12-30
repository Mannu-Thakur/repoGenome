export enum ImpactTargetType {
  FILE = 'FILE',
  SYMBOL = 'SYMBOL',
  MODULE = 'MODULE'
}

export interface AffectedComponent {
  id: string;
  type: 'api' | 'service' | 'database' | 'file' | ImpactTargetType;
  name: string;
  qualified_name?: string;
  confidence?: 'high' | 'medium' | 'low' | number;
  depth?: number;
  filePath?: string;
  path?: string;
  reason?: string;
}

export interface BlastRadius {
  directDependencies: number;
  transitiveDependencies: number;
  affectedFiles: number;
  affectedSymbols: number;
}

export interface TestImpactItem {
  id?: string;
  testPath?: string;
  testFile?: string;
  testName: string;
  confidence?: 'high' | 'medium' | 'low' | number;
  reason?: string;
  coverage?: number;
}

export interface ImpactResult {
  repository_id?: string;
  target?: string;
  score?: number;
  score_percentage?: number;
  risk_level?: 'NONE' | 'LOW' | 'MODERATE' | 'HIGH' | 'CRITICAL';
  affected_components?: AffectedComponent[];
  affected_tests?: TestImpactItem[];
  affected_symbols_count?: number;
  truncated?: boolean;
  found_target?: boolean;
  summary?: string;
  id?: string;
  targetId?: string;
  targetType?: ImpactTargetType;
  affectedComponents?: AffectedComponent[];
  blastRadius?: BlastRadius;
  testImpact?: TestImpactItem[];
}

