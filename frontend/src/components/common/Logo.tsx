import React from 'react';

interface LogoProps {
  collapsed?: boolean;
  onClick?: () => void;
  size?: 'sm' | 'md' | 'lg';
}

export const Logo: React.FC<LogoProps> = ({ collapsed = false, onClick, size = 'md' }) => {
  const iconSize = size === 'sm' ? 28 : size === 'lg' ? 40 : 34;

  return (
    <button
      onClick={onClick}
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: '10px',
        background: 'none',
        border: 'none',
        cursor: onClick ? 'pointer' : 'default',
        padding: 0,
        textDecoration: 'none',
        flexShrink: 0
      }}
      aria-label="RepoGenome Home"
    >
      {/* High-Tech Custom SVG Logo Mark (DNA Genome Double Helix + Graph Nodes) */}
      <div
        className="logo-mark"
        style={{
          width: iconSize,
          height: iconSize,
          borderRadius: '10px',
          background: 'linear-gradient(135deg, rgba(56, 189, 248, 0.22) 0%, rgba(168, 85, 247, 0.18) 50%, rgba(52, 211, 153, 0.15) 100%)',
          border: '1px solid rgba(56, 189, 248, 0.4)',
          boxShadow: '0 0 16px rgba(56, 189, 248, 0.35), inset 0 1px 0 rgba(255, 255, 255, 0.4)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          transition: 'all var(--t-fast)',
          flexShrink: 0
        }}
      >
        <svg
          width={iconSize - 12}
          height={iconSize - 12}
          viewBox="0 0 24 24"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
        >
          {/* Glowing Helix Curves */}
          <path
            d="M4 6C8 6 10 18 14 18C17 18 19 14 20 12"
            stroke="url(#logo_grad_1)"
            strokeWidth="2.2"
            strokeLinecap="round"
          />
          <path
            d="M4 18C8 18 10 6 14 6C17 6 19 10 20 12"
            stroke="url(#logo_grad_2)"
            strokeWidth="2.2"
            strokeLinecap="round"
          />
          {/* Code Graph Connection Rungs */}
          <line x1="8" y1="8.5" x2="8" y2="15.5" stroke="rgba(255,255,255,0.4)" strokeWidth="1.5" strokeDasharray="1 2" />
          <line x1="12" y1="9" x2="12" y2="15" stroke="rgba(255,255,255,0.4)" strokeWidth="1.5" strokeDasharray="1 2" />
          <line x1="16" y1="8.5" x2="16" y2="15.5" stroke="rgba(255,255,255,0.4)" strokeWidth="1.5" strokeDasharray="1 2" />
          {/* Genome Nodes */}
          <circle cx="8" cy="8.5" r="1.8" fill="#38bdf8" />
          <circle cx="8" cy="15.5" r="1.8" fill="#c084fc" />
          <circle cx="12" cy="12" r="2.2" fill="#34d399" />
          <circle cx="16" cy="8.5" r="1.8" fill="#c084fc" />
          <circle cx="16" cy="15.5" r="1.8" fill="#38bdf8" />

          <defs>
            <linearGradient id="logo_grad_1" x1="4" y1="6" x2="20" y2="18" gradientUnits="userSpaceOnUse">
              <stop stopColor="#38bdf8" />
              <stop offset="0.5" stopColor="#c084fc" />
              <stop offset="1" stopColor="#34d399" />
            </linearGradient>
            <linearGradient id="logo_grad_2" x1="4" y1="18" x2="20" y2="6" gradientUnits="userSpaceOnUse">
              <stop stopColor="#34d399" />
              <stop offset="0.5" stopColor="#38bdf8" />
              <stop offset="1" stopColor="#c084fc" />
            </linearGradient>
          </defs>
        </svg>
      </div>

      {/* Brand Typography */}
      {!collapsed && (
        <div style={{ display: 'flex', flexDirection: 'column', textAlign: 'left', lineHeight: 1 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '3px' }}>
            <span
              style={{
                fontSize: size === 'lg' ? '18px' : '15px',
                fontWeight: 800,
                letterSpacing: '-0.03em',
                color: 'var(--text-primary)',
                fontFamily: 'inherit'
              }}
            >
              Repo
            </span>
            <span
              style={{
                fontSize: size === 'lg' ? '18px' : '15px',
                fontWeight: 800,
                letterSpacing: '-0.03em',
                background: 'linear-gradient(135deg, #38bdf8 0%, #c084fc 100%)',
                WebkitBackgroundClip: 'text',
                WebkitTextFillColor: 'transparent',
                fontFamily: 'inherit'
              }}
            >
              Genome
            </span>
          </div>
          <span style={{ fontSize: '9px', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.12em', color: 'var(--text-muted)', marginTop: '2px' }}>
            Architecture Engine
          </span>
        </div>
      )}
    </button>
  );
};

export default Logo;
