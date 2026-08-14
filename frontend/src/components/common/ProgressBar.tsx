import React from 'react';

interface ProgressBarProps {
  progress: number;
  message?: string;
  className?: string;
}

export const ProgressBar: React.FC<ProgressBarProps> = ({ progress, message, className = '' }) => {
  const clampedProgress = Math.min(100, Math.max(0, progress));
  
  return (
    <div className={`w-full ${className}`}>
      {message && (
        <div className="mb-2 flex items-center justify-between text-sm" style={{ color: 'var(--text-primary)' }}>
          <span className="font-medium">{message}</span>
          <span style={{ color: 'var(--text-tertiary)' }}>{Math.round(clampedProgress)}%</span>
        </div>
      )}
      <div className="h-2.5 w-full overflow-hidden rounded-full" style={{ background: 'var(--glass-bg)', border: '1px solid var(--glass-border)' }}>
        <div
          className="h-full rounded-full transition-all duration-500 ease-out"
          style={{ width: `${clampedProgress}%`, background: 'var(--accent-gradient, linear-gradient(135deg, #38bdf8 0%, #8b5cf6 100%))' }}
        />
      </div>
    </div>
  );
};
