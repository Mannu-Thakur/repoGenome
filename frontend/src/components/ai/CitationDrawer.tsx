import React from 'react';
import { FileCode, X, ArrowDown } from 'lucide-react';

export interface Citation {
  id: string;
  sourcePath: string;
  lineNumber?: number;
  content: string;
  graphPath?: {
    nodes: string[];
    edges: string[];
  };
}

interface CitationDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  citation: Citation | null;
}

export const CitationDrawer: React.FC<CitationDrawerProps> = ({ isOpen, onClose, citation }) => {
  if (!isOpen || !citation) return null;

  return (
    <div
      style={{
        position: 'fixed',
        top: 0,
        bottom: 0,
        right: 0,
        width: 400,
        background: 'var(--bg-surface-elevated)',
        borderLeft: '1px solid var(--glass-border-hover)',
        boxShadow: 'var(--glass-shadow-lg)',
        zIndex: 200,
        display: 'flex',
        flexDirection: 'column',
        backdropFilter: 'blur(24px)',
        WebkitBackdropFilter: 'blur(24px)'
      }}
      className="animate-fade-in"
    >
      {/* Header */}
      <div
        style={{
          padding: '16px 20px',
          borderBottom: '1px solid var(--glass-border)',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          background: 'var(--bg-base)'
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <FileCode style={{ width: 16, height: 16, color: 'var(--emerald)' }} />
          <h3 style={{ fontSize: 14, fontWeight: 700, color: 'var(--text-primary)', margin: 0, letterSpacing: '-0.01em' }}>
            Source Citation
          </h3>
        </div>
        <button
          onClick={onClose}
          style={{
            background: 'transparent',
            border: 'none',
            color: 'var(--text-muted)',
            cursor: 'pointer',
            padding: 4,
            borderRadius: 'var(--radius-sm)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            transition: 'all 0.15s'
          }}
          onMouseEnter={(e) => e.currentTarget.style.color = 'var(--text-primary)'}
          onMouseLeave={(e) => e.currentTarget.style.color = 'var(--text-muted)'}
        >
          <X style={{ width: 18, height: 18 }} />
        </button>
      </div>

      {/* Content */}
      <div style={{ flex: 1, overflowY: 'auto', padding: 20, display: 'flex', flexDirection: 'column', gap: 20 }}>
        <div>
          <h4 className="sidebar-section-label" style={{ marginBottom: 8 }}>Location</h4>
          <div
            style={{
              padding: '10px 14px',
              borderRadius: 'var(--radius-md)',
              background: 'var(--bg-base)',
              border: '1px solid var(--glass-border)',
              fontFamily: 'JetBrains Mono, monospace',
              fontSize: 12,
              color: 'var(--text-primary)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between'
            }}
          >
            <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', marginRight: 8 }}>
              {citation.sourcePath}
            </span>
            {citation.lineNumber && (
              <span style={{ fontWeight: 700, color: 'var(--emerald)', flexShrink: 0 }}>
                L{citation.lineNumber}
              </span>
            )}
          </div>
        </div>

        <div>
          <h4 className="sidebar-section-label" style={{ marginBottom: 8 }}>Code Snippet</h4>
          <pre
            style={{
              padding: 14,
              borderRadius: 'var(--radius-md)',
              background: '#09090b',
              border: '1px solid var(--glass-border)',
              fontFamily: 'JetBrains Mono, monospace',
              fontSize: 12,
              color: 'var(--text-secondary)',
              overflowX: 'auto',
              lineHeight: 1.5
            }}
          >
            <code>{citation.content}</code>
          </pre>
        </div>

        {citation.graphPath && (
          <div>
            <h4 className="sidebar-section-label" style={{ marginBottom: 8 }}>Graph Path Reasoning</h4>
            <div
              style={{
                padding: 14,
                borderRadius: 'var(--radius-md)',
                background: 'var(--bg-base)',
                border: '1px solid var(--glass-border)',
                display: 'flex',
                flexDirection: 'column',
                gap: 8
              }}
            >
              {citation.graphPath.nodes.map((node, i) => (
                <React.Fragment key={`node-${i}`}>
                  <div
                    style={{
                      padding: '8px 12px',
                      borderRadius: 'var(--radius-sm)',
                      background: 'var(--bg-surface)',
                      border: '1px solid var(--glass-border)',
                      fontSize: 12,
                      fontWeight: 600,
                      color: 'var(--text-primary)',
                      textAlign: 'center',
                      fontFamily: 'JetBrains Mono, monospace'
                    }}
                  >
                    {node}
                  </div>
                  {i < citation.graphPath!.edges.length && (
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6, color: 'var(--text-tertiary)' }}>
                      <ArrowDown style={{ width: 12, height: 12 }} />
                      <span style={{ fontSize: 10, fontFamily: 'JetBrains Mono, monospace' }}>{citation.graphPath!.edges[i]}</span>
                    </div>
                  )}
                </React.Fragment>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
