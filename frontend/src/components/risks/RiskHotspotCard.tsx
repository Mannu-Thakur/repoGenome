import React, { useState } from 'react';
import { GitGraph, Play } from 'lucide-react';
import useAppStore from '../../store/useAppStore';

export type RiskSeverity = 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW';

export interface RiskHotspot {
  id: string;
  title: string;
  severity: RiskSeverity;
  type: string; // e.g. "God class", "Circular dependency", "Layer violation", "High churn"
  target: string;
  target_name?: string | null;
  graph_node_id?: string | null;
  explanation: string;
  evidence: any;
  recommendations: string[];
}

interface RiskHotspotCardProps {
  risk: RiskHotspot;
}

const SeverityBadge = ({ severity }: { severity: RiskSeverity }) => {
  const badgeClass = 
    severity === 'CRITICAL' ? 'badge-danger' :
    severity === 'HIGH' ? 'badge-warning' :
    severity === 'MEDIUM' ? 'badge-info' : 'badge-success';

  return (
    <span className={`badge ${badgeClass}`}>
      <span className="badge-dot" />
      {severity}
    </span>
  );
};

export const RiskHotspotCard: React.FC<RiskHotspotCardProps> = ({ risk }) => {
  const [showEvidence, setShowEvidence] = useState(false);
  const setSelectedImpactTarget = useAppStore((state) => state.setSelectedImpactTarget);
  const setSelectedGraphNodeId = useAppStore((state) => state.setSelectedGraphNodeId);
  const setActiveTab = useAppStore((state) => state.setActiveTab);

  const cardClass = risk.severity === 'CRITICAL' ? 'glass-card-elevated' : 'glass-card';

  const handleAnalyzeTarget = () => {
    setSelectedImpactTarget(risk.target_name || risk.target);
    setActiveTab('impact-analysis');
  };

  const handleViewInGraph = () => {
    if (!risk.graph_node_id) return;
    setSelectedGraphNodeId(risk.graph_node_id);
    setActiveTab('graph-explorer');
  };

  return (
    <div className={cardClass} style={{ padding: 20, display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 10 }}>
          <SeverityBadge severity={risk.severity} />
          <span style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-tertiary)', background: 'var(--glass-bg)', padding: '2px 8px', borderRadius: 'var(--radius-sm)', border: '1px solid var(--glass-border)' }}>
            {risk.type}
          </span>
        </div>
        <h3 style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)', margin: 0, lineHeight: 1.3 }}>
          {risk.title}
        </h3>
      </div>

      <div>
        <span style={{ fontFamily: 'JetBrains Mono, monospace', fontSize: 11, color: 'var(--accent-hover)', background: 'var(--accent-subtle)', padding: '3px 8px', borderRadius: 'var(--radius-sm)', border: '1px solid rgba(59, 130, 246, 0.2)', display: 'inline-block', wordBreak: 'break-all' }}>
          {risk.target}
        </span>
      </div>

      <p style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.5, margin: 0 }}>
        {risk.explanation}
      </p>

      {risk.recommendations && risk.recommendations.length > 0 && (
        <div style={{ background: 'rgba(52, 211, 153, 0.06)', border: '1px solid rgba(52, 211, 153, 0.15)', borderRadius: 'var(--radius-md)', padding: 12 }}>
          <h4 style={{ fontSize: 12, fontWeight: 600, color: 'var(--emerald)', marginBottom: 6, display: 'flex', alignItems: 'center', gap: 4 }}>
            <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" /></svg>
            Recommendations
          </h4>
          <ul style={{ paddingLeft: 16, fontSize: 12, color: 'var(--text-secondary)', display: 'flex', flexDirection: 'column', gap: 4 }}>
            {risk.recommendations.map((rec, idx) => (
              <li key={idx}>{rec}</li>
            ))}
          </ul>
        </div>
      )}

      {risk.evidence && (
        <div style={{ marginTop: 'auto', paddingTop: 6 }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <button 
              onClick={() => setShowEvidence(!showEvidence)}
              style={{ fontSize: 12, color: 'var(--text-tertiary)', background: 'none', border: 'none', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 4 }}
            >
              <svg className={`w-3.5 h-3.5 transform transition-transform ${showEvidence ? 'rotate-90' : ''}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
              </svg>
              {showEvidence ? 'Hide Evidence' : 'Show Evidence'}
            </button>

            <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              {risk.graph_node_id && (
                <button
                  onClick={handleViewInGraph}
                  className="btn-ghost"
                  style={{ fontSize: 11, padding: '4px 10px', gap: 4 }}
                >
                  <GitGraph style={{ width: 12, height: 12, color: '#c084fc' }} />
                  <span>View in Graph</span>
                </button>
              )}
              <button
                onClick={handleAnalyzeTarget}
                className="btn-ghost"
                style={{ fontSize: 11, padding: '4px 10px', gap: 4 }}
              >
                <Play style={{ width: 12, height: 12, color: 'var(--accent-hover)' }} />
                <span>Analyze Blast</span>
              </button>
            </div>
          </div>
          
          {showEvidence && (
            <div style={{ marginTop: 8, background: 'rgba(5, 8, 16, 0.9)', borderRadius: 'var(--radius-md)', padding: 12, border: '1px solid var(--glass-border)', overflowX: 'auto' }}>
              <pre style={{ fontSize: 11, color: '#34d399', fontFamily: 'JetBrains Mono, monospace', margin: 0 }}>
                {JSON.stringify(risk.evidence, null, 2)}
              </pre>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default RiskHotspotCard;


