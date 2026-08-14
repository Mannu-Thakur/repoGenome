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
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, padding: '8px 0 16px 0', justifyContent: 'center' }}>
      {suggestions.map((item, idx) => {
        const Icon = item.icon;
        return (
          <button
            key={idx}
            onClick={() => onSelect(item.prompt)}
            className="skeuo-btn"
            style={{
              borderRadius: 9999,
              padding: '7px 15px'
            }}
          >
            <Icon style={{ width: 14, height: 14, color: item.color, flexShrink: 0 }} />
            <span>{item.label}</span>
          </button>
        );
      })}
    </div>
  );
};

export default PromptSuggestions;
