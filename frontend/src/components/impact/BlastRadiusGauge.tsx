import React from 'react';
import { ShieldAlert, ShieldCheck, Activity, Layers, FileCode2, TestTube2 } from 'lucide-react';

interface BlastRadiusGaugeProps {
  score?: number; // 0-100 or 0-1
  riskLevel?: 'NONE' | 'LOW' | 'MODERATE' | 'HIGH' | 'CRITICAL';
  targetSymbol?: string;
  affectedCount?: number;
  maxDepth?: number;
  testCount?: number;
  summary?: string;
  foundTarget?: boolean;
  hasAnalyzed?: boolean;
}

export const BlastRadiusGauge: React.FC<BlastRadiusGaugeProps> = ({
  score = 0,
  riskLevel,
  targetSymbol = '',
  affectedCount = 0,
  maxDepth = 3,
  testCount = 0,
  summary,
  foundTarget = false,
  hasAnalyzed = false
}) => {
  // Standardize score to integer 0-100
  const scoreVal = score <= 1.0 && score > 0 && !Number.isInteger(score) 
    ? Math.round(score * 100) 
    : Math.round(score || 0);

  // Compute risk level if not explicitly provided
  let computedRisk = riskLevel;
  if (!computedRisk) {
    if (scoreVal === 0) computedRisk = 'NONE';
    else if (scoreVal <= 30) computedRisk = 'LOW';
    else if (scoreVal <= 65) computedRisk = 'MODERATE';
    else if (scoreVal <= 85) computedRisk = 'HIGH';
    else computedRisk = 'CRITICAL';
  }

  // Color config based on risk level
  const getTheme = () => {
    switch (computedRisk) {
      case 'LOW':
        return { color: '#34d399', bg: 'rgba(52, 211, 153, 0.1)', border: 'rgba(52, 211, 153, 0.25)', label: 'LOW IMPACT' };
      case 'MODERATE':
        return { color: '#fbbf24', bg: 'rgba(251, 191, 36, 0.1)', border: 'rgba(251, 191, 36, 0.25)', label: 'MODERATE IMPACT' };
      case 'HIGH':
        return { color: '#fb7185', bg: 'rgba(251, 113, 133, 0.1)', border: 'rgba(251, 113, 133, 0.25)', label: 'HIGH BLAST RADIUS' };
      case 'CRITICAL':
        return { color: '#f43f5e', bg: 'rgba(244, 63, 94, 0.15)', border: 'rgba(244, 63, 94, 0.35)', label: 'CRITICAL BLAST RADIUS' };
      default:
        return { color: '#64748b', bg: 'rgba(100, 116, 139, 0.1)', border: 'rgba(100, 116, 139, 0.2)', label: 'IDLE / NO IMPACT' };
    }
  };

  const theme = getTheme();

  // SVG Gauge dimensions
  const radius = 64;
  const strokeWidth = 9;
  const normalizedRadius = radius - strokeWidth / 2;
  const circumference = normalizedRadius * 2 * Math.PI;
  const strokeDashoffset = circumference - (scoreVal / 100) * circumference;

  return (
    <div style={{ width: '100%', display: 'flex', flexDirection: 'column', gap: 16 }}>
      {/* Header with Title and Risk Pill */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <Activity style={{ width: 18, height: 18, color: theme.color }} />
          <h3 style={{ fontSize: 14, fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
            Blast Radius Score
          </h3>
        </div>
        <span
          style={{
            fontSize: 10,
            fontWeight: 700,
            padding: '3px 10px',
            borderRadius: 'var(--radius-full)',
            background: theme.bg,
            border: `1px solid ${theme.border}`,
            color: theme.color,
            letterSpacing: '0.06em',
            textTransform: 'uppercase'
          }}
        >
          {theme.label}
        </span>
      </div>

      {/* Donut Gauge & Core Score */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '12px 0', position: 'relative' }}>
        <svg
          height={radius * 2}
          width={radius * 2}
          style={{ transform: 'rotate(-90deg)', filter: scoreVal > 0 ? `drop-shadow(0 0 14px ${theme.color}45)` : 'none' }}
        >
          <circle
            stroke="rgba(255, 255, 255, 0.06)"
            fill="transparent"
            strokeWidth={strokeWidth}
            r={normalizedRadius}
            cx={radius}
            cy={radius}
          />
          <circle
            stroke={theme.color}
            fill="transparent"
            strokeWidth={strokeWidth}
            strokeDasharray={`${circumference} ${circumference}`}
            style={{ strokeDashoffset, transition: 'stroke-dashoffset 0.8s cubic-bezier(0.4, 0, 0.2, 1)' }}
            r={normalizedRadius}
            cx={radius}
            cy={radius}
            strokeLinecap="round"
          />
        </svg>

        <div style={{ position: 'absolute', display: 'flex', flexDirection: 'column', alignItems: 'center', textAlign: 'center' }}>
          <span style={{ fontSize: 32, fontWeight: 800, color: 'var(--text-primary)', lineHeight: 1, letterSpacing: '-0.02em' }}>
            {hasAnalyzed && foundTarget ? scoreVal : scoreVal > 0 ? scoreVal : '0'}
            <span style={{ fontSize: 16, fontWeight: 600, color: theme.color }}>%</span>
          </span>
          <span style={{ fontSize: 10, fontWeight: 600, color: 'var(--text-tertiary)', marginTop: 4, textTransform: 'uppercase', letterSpacing: '0.08em' }}>
            Impact Index
          </span>
        </div>
      </div>

      {/* Breakdown Metrics Cards (2x2 Grid) */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: 10 }}>
        <div style={{ padding: '10px 12px', background: 'var(--glass-bg)', borderRadius: 'var(--radius-md)', border: '1px solid var(--glass-border)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: 'var(--text-tertiary)', fontSize: 11, marginBottom: 4 }}>
            <Layers style={{ width: 13, height: 13, color: '#60a5fa' }} />
            <span>Affected Nodes</span>
          </div>
          <span style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)' }}>
            {hasAnalyzed ? affectedCount : '—'}
          </span>
        </div>

        <div style={{ padding: '10px 12px', background: 'var(--glass-bg)', borderRadius: 'var(--radius-md)', border: '1px solid var(--glass-border)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: 'var(--text-tertiary)', fontSize: 11, marginBottom: 4 }}>
            <Activity style={{ width: 13, height: 13, color: '#c084fc' }} />
            <span>Max Depth</span>
          </div>
          <span style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)' }}>
            {hasAnalyzed && affectedCount > 0 ? `${maxDepth} Hops` : '—'}
          </span>
        </div>

        <div style={{ padding: '10px 12px', background: 'var(--glass-bg)', borderRadius: 'var(--radius-md)', border: '1px solid var(--glass-border)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: 'var(--text-tertiary)', fontSize: 11, marginBottom: 4 }}>
            <TestTube2 style={{ width: 13, height: 13, color: '#34d399' }} />
            <span>Impacted Tests</span>
          </div>
          <span style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)' }}>
            {hasAnalyzed ? testCount : '—'}
          </span>
        </div>

        <div style={{ padding: '10px 12px', background: 'var(--glass-bg)', borderRadius: 'var(--radius-md)', border: '1px solid var(--glass-border)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: 'var(--text-tertiary)', fontSize: 11, marginBottom: 4 }}>
            <FileCode2 style={{ width: 13, height: 13, color: '#f59e0b' }} />
            <span>Target Symbol</span>
          </div>
          <span style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-primary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', display: 'block' }} title={targetSymbol || 'None'}>
            {targetSymbol || 'None'}
          </span>
        </div>
      </div>

      {/* Contextual Narrative Insight */}
      <div
        style={{
          padding: '10px 12px',
          borderRadius: 'var(--radius-md)',
          background: 'rgba(255, 255, 255, 0.02)',
          border: '1px dashed var(--glass-border)',
          fontSize: 12,
          color: 'var(--text-secondary)',
          display: 'flex',
          alignItems: 'flex-start',
          gap: 8
        }}
      >
        {computedRisk === 'CRITICAL' || computedRisk === 'HIGH' ? (
          <ShieldAlert style={{ width: 16, height: 16, color: theme.color, flexShrink: 0, marginTop: 1 }} />
        ) : (
          <ShieldCheck style={{ width: 16, height: 16, color: theme.color, flexShrink: 0, marginTop: 1 }} />
        )}
        <div style={{ lineHeight: 1.45 }}>
          {!hasAnalyzed ? (
            <span>Enter a symbol or click a quick sample above to compute blast radius.</span>
          ) : !foundTarget ? (
            <span>No downstream dependency tree found for symbol <strong>{targetSymbol}</strong>. Score is 0%.</span>
          ) : (
            summary || <span>Analysis complete. Modifying <strong>{targetSymbol}</strong> has a <strong>{computedRisk}</strong> impact radius across the codebase.</span>
          )}
        </div>
      </div>
    </div>
  );
};

export default BlastRadiusGauge;
