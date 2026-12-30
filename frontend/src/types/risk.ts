export type RiskSeverityLevel = 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW';

export interface RiskFinding {
  id: string;
  title: string;
  severity: RiskSeverityLevel | string;
  type: string;
  score: number;
  target: string;
  target_name?: string | null;
  graph_node_id?: string | null;
  explanation: string;
  evidence?: Record<string, any>;
  recommendations: string[];
}

export interface RiskSummary {
  risk_score: number;
  total_findings: number;
  findings_by_severity: Record<string, number>;
  findings_by_type?: Record<string, number>;
}

