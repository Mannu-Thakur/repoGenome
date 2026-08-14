import React from 'react';
import { LucideIcon, Activity } from 'lucide-react';

interface StatCardProps {
  value: string | number;
  label?: string;
  title?: string;
  subtext?: string;
  subtitle?: string;
  icon?: LucideIcon;
  accentColor?: 'indigo' | 'green' | 'red' | 'yellow' | 'blue';
  onClick?: () => void;
}

export const StatCard: React.FC<StatCardProps> = ({ 
  value, 
  label, 
  title, 
  subtext, 
  subtitle, 
  icon: Icon = Activity, 
  accentColor = 'indigo',
  onClick
}) => {
  const displayLabel = label || title || '';
  const displaySubtext = subtext || subtitle;

  const colorStyles: Record<string, { badge: string; border: string; text: string }> = {
    indigo: { badge: 'rgba(139, 92, 246, 0.16)', border: 'rgba(139, 92, 246, 0.3)', text: '#a78bfa' },
    purple: { badge: 'rgba(168, 85, 247, 0.16)', border: 'rgba(168, 85, 247, 0.3)', text: '#c084fc' },
    green: { badge: 'rgba(16, 185, 129, 0.16)', border: 'rgba(16, 185, 129, 0.3)', text: '#34d399' },
    emerald: { badge: 'rgba(16, 185, 129, 0.16)', border: 'rgba(16, 185, 129, 0.3)', text: '#34d399' },
    red: { badge: 'rgba(244, 63, 94, 0.16)', border: 'rgba(244, 63, 94, 0.3)', text: '#fb7185' },
    rose: { badge: 'rgba(244, 63, 94, 0.16)', border: 'rgba(244, 63, 94, 0.3)', text: '#fb7185' },
    yellow: { badge: 'rgba(245, 158, 11, 0.16)', border: 'rgba(245, 158, 11, 0.3)', text: '#fbbf24' },
    amber: { badge: 'rgba(245, 158, 11, 0.16)', border: 'rgba(245, 158, 11, 0.3)', text: '#fbbf24' },
    blue: { badge: 'rgba(56, 189, 248, 0.16)', border: 'rgba(56, 189, 248, 0.3)', text: '#38bdf8' },
    cyan: { badge: 'rgba(6, 182, 212, 0.16)', border: 'rgba(6, 182, 212, 0.3)', text: '#22d3ee' },
  };

  const normalizedColor = (accentColor || '').toLowerCase().replace('var(--', '').replace(')', '');
  const style = colorStyles[normalizedColor] || colorStyles[accentColor] || colorStyles.indigo;

  return (
    <div 
      className="glass-card" 
      onClick={onClick}
      style={{
        padding: '20px 22px',
        position: 'relative',
        overflow: 'hidden',
        cursor: onClick ? 'pointer' : 'default',
        transition: 'all var(--t-base)'
      }}
    >
      <div style={{ position: 'absolute', top: 0, left: 0, bottom: 0, width: 3, background: style.text, boxShadow: `0 0 10px ${style.text}` }} />
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <div>
          <p style={{ fontSize: 11, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', color: 'var(--text-tertiary)' }}>
            {displayLabel}
          </p>
          <p style={{ fontSize: 28, fontWeight: 800, color: 'var(--text-primary)', marginTop: 6, letterSpacing: '-0.03em', lineHeight: 1.1 }}>
            {value}
          </p>
          {displaySubtext && (
            <p style={{ fontSize: 12, color: 'var(--text-tertiary)', marginTop: 4, fontWeight: 500 }}>
              {displaySubtext}
            </p>
          )}
        </div>
        <div style={{
          width: 44,
          height: 44,
          borderRadius: 'var(--radius-md, 12px)',
          background: style.badge,
          border: `1px solid ${style.border}`,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          flexShrink: 0,
          boxShadow: `0 0 16px ${style.badge}`
        }}>
          <Icon style={{ width: 22, height: 22, color: style.text }} />
        </div>
      </div>
    </div>
  );
};

export default StatCard;
