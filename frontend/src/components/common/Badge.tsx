import React from 'react';

type BadgeType = 'RiskLevel' | 'QueryType' | 'JobStatus' | 'Default';
type Variant = 'low' | 'medium' | 'high' | 'critical' | 'blue' | 'indigo' | 'gray';

interface BadgeProps {
  type?: BadgeType;
  variant?: Variant;
  children: React.ReactNode;
  className?: string;
}

const getStyles = (variant: Variant = 'gray') => {
  const styles = {
    low: 'badge-success',
    medium: 'badge-warning',
    high: 'badge-warning',
    critical: 'badge-danger',
    blue: 'badge-info',
    indigo: 'badge-purple',
    gray: 'badge-info',
  };
  return styles[variant] || styles.gray;
};

export const Badge: React.FC<BadgeProps> = ({ variant = 'gray', children, className = '' }) => {
  return (
    <span className={`badge ${getStyles(variant)} ${className}`}>
      <span className="badge-dot" />
      {children}
    </span>
  );
};

export default Badge;
