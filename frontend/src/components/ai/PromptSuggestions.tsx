import React from 'react';
import { ShieldCheck, Layers, Network, Database } from 'lucide-react';

interface PromptSuggestionsProps {
  onSelect: (prompt: string) => void;
}

export const PromptSuggestions: React.FC<PromptSuggestionsProps> = ({ onSelect }) => {
  const suggestions = [
    { label: "Authentication handler", prompt: "Where is request authentication handled?", icon: ShieldCheck, color: 'var(--cyan)' },
    { label: "Schema impact analysis", prompt: "What components are affected by schema changes?", icon: Layers, color: 'var(--accent)' },
    { label: "Circular dependencies", prompt: "Identify circular dependencies in the graph", icon: Network, color: 'var(--purple)' },
    { label: "API & Data Models", prompt: "Explain core data models & API routes", icon: Database, color: 'var(--emerald)' }
  ];

  return (
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, padding: '6px 0 14px 0' }}>
      {suggestions.map((item, idx) => {
        const Icon = item.icon;
        return (
          <button
            key={idx}
            onClick={() => onSelect(item.prompt)}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 7,
              padding: '6px 13px',
              fontSize: 12,
              fontWeight: 500,
              color: 'var(--text-secondary)',
              background: 'var(--glass-bg)',
              backdropFilter: 'blur(16px)',
              border: '1px solid var(--glass-border)',
              borderRadius: 'var(--radius-full)',
              cursor: 'pointer',
              transition: 'all var(--t-fast)',
              fontFamily: 'inherit',
              boxShadow: '0 2px 8px rgba(0, 0, 0, 0.2)'
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.background = 'var(--glass-bg-hover)';
              e.currentTarget.style.borderColor = 'var(--glass-border-hover)';
              e.currentTarget.style.color = 'var(--text-primary)';
              e.currentTarget.style.transform = 'translateY(-1px)';
              e.currentTarget.style.boxShadow = '0 4px 14px rgba(0, 0, 0, 0.3), 0 0 12px rgba(56, 189, 248, 0.2)';
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.background = 'var(--glass-bg)';
              e.currentTarget.style.borderColor = 'var(--glass-border)';
              e.currentTarget.style.color = 'var(--text-secondary)';
              e.currentTarget.style.transform = 'translateY(0)';
              e.currentTarget.style.boxShadow = '0 2px 8px rgba(0, 0, 0, 0.2)';
            }}
          >
            <Icon style={{ width: 13, height: 13, color: item.color, flexShrink: 0 }} />
            <span>{item.label}</span>
          </button>
        );
      })}
    </div>
  );
};

export default PromptSuggestions;
