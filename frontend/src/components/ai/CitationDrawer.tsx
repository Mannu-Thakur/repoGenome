import React, { useEffect, useRef } from 'react';
import { FileCode, X, ArrowDown } from 'lucide-react';
import { Citation } from '../../types/ai';
export type { Citation };

interface CitationDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  citation: Citation | null;
}

export const CitationDrawer: React.FC<CitationDrawerProps> = ({ isOpen, onClose, citation }) => {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const drawer = dialog.current;
    if (!isOpen || !drawer) return;
    drawer.showModal();
    return () => drawer.close();
  }, [isOpen, citation]);
  if (!isOpen || !citation) return null;

  return (
    <dialog
      ref={dialog}
      aria-label="Source citation"
      onCancel={onClose}
      className="citation-dialog skeuo-card animate-fade-in"
      style={{
        position: 'fixed',
        top: 0,
        bottom: 0,
        right: 0,
        left: 'auto',
        margin: 0,
        padding: 0,
        height: '100dvh',
        maxHeight: '100dvh',
        overflowWrap: 'anywhere',
        color: 'var(--text-primary)',
        width: 420,
        maxWidth: '100vw',
        borderRadius: '24px 0 0 24px',
        zIndex: 200,
        display: 'flex',
        flexDirection: 'column'
      }}
    >
      {/* Header */}
      <div
        className="skeuo-header-plate"
        style={{
          padding: '18px 24px'
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <div className="skeuo-icon-plate" style={{ width: 28, height: 28 }}>
            <FileCode style={{ width: 16, height: 16, color: '#34d399' }} />
          </div>
          <h3 style={{ fontSize: 15, fontWeight: 700, color: 'var(--text-primary)', margin: 0, letterSpacing: '-0.01em', textShadow: '0 1px 2px rgba(0,0,0,0.5)' }}>
            Source Citation
          </h3>
        </div>
        <button
          aria-label="Close citation"
          onClick={onClose}
          className="skeuo-btn"
          style={{
            padding: 6,
            borderRadius: 9999,
            width: 30,
            height: 30
          }}
        >
          <X style={{ width: 16, height: 16 }} />
        </button>
      </div>

      {/* Content */}
      <div style={{ flex: 1, overflowY: 'auto', padding: 24, display: 'flex', flexDirection: 'column', gap: 20 }}>
        <div>
          <h4 className="sidebar-section-label" style={{ marginBottom: 10 }}>Location</h4>
          <div
            className="skeuo-slot"
            style={{
              padding: '12px 16px',
              fontFamily: 'JetBrains Mono, monospace',
              fontSize: 12,
              color: 'var(--text-primary)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between'
            }}
          >
            <span style={{ minWidth: 0, marginRight: 8 }}>
              {citation.sourcePath || citation.file || 'Unknown file'}
            </span>
            {(citation.lineNumber || citation.startLine) && (
              <span style={{ fontWeight: 700, color: '#34d399', flexShrink: 0 }}>
                L{citation.lineNumber || citation.startLine}
              </span>
            )}
          </div>
        </div>

        <div>
          <h4 className="sidebar-section-label" style={{ marginBottom: 10 }}>Code Snippet</h4>
          <pre
            className="skeuo-slot"
            style={{
              padding: 16,
              fontFamily: 'JetBrains Mono, monospace',
              fontSize: 12,
              color: '#e2e8f0',
              overflowX: 'auto',
              lineHeight: 1.5
            }}
          >
            <code>{citation.content || citation.text || '// No snippet content available'}</code>
          </pre>
        </div>

        {citation.graphPath && (
          <div>
            <h4 className="sidebar-section-label" style={{ marginBottom: 10 }}>Graph Path Reasoning</h4>
            <div
              className="skeuo-slot"
              style={{
                padding: 16,
                display: 'flex',
                flexDirection: 'column',
                gap: 8
              }}
            >
              {citation.graphPath.nodes.map((node, i) => (
                <React.Fragment key={`node-${i}`}>
                  <div
                    className="skeuo-card"
                    style={{
                      padding: '10px 14px',
                      borderRadius: 10,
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
    </dialog>
  );
};
