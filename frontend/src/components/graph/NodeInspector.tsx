import React, { useState } from 'react';
import { X, Play, FileCode, ArrowRight, ArrowLeft, Copy, Check } from 'lucide-react';

interface NodeInspectorProps {
  node?: any | null;
  onClose?: () => void;
  onRunImpact?: (nodeId: string) => void;
  onSelectRelatedNode?: (nodeId: string) => void;
}

export const NodeInspector: React.FC<NodeInspectorProps> = ({ 
  node = null, 
  onClose = () => {}, 
  onRunImpact = () => {},
  onSelectRelatedNode = () => {}
}) => {
  const [copied, setCopied] = useState(false);

  if (!node) {
    return (
      <div style={{ height: '100%', width: '100%', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', padding: 24, textAlign: 'center', color: 'var(--text-muted)' }}>
        <FileCode style={{ width: 32, height: 32, opacity: 0.3, marginBottom: 12 }} />
        <p style={{ fontSize: 13, fontWeight: 500, margin: 0 }}>Select a node in the graph</p>
        <p style={{ fontSize: 11, marginTop: 4 }}>Click on any component or service node to view call dependencies and source metrics.</p>
      </div>
    );
  }

  const incoming = node.incoming || [];
  const outgoing = node.outgoing || [];
  const filePath = node.filePath || node.filepath || '';

  const handleCopyPath = () => {
    if (!filePath) return;
    navigator.clipboard.writeText(filePath);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div style={{ height: '100%', display: 'flex', flexDirection: 'column', background: 'transparent' }}>
      {/* Header */}
      <div style={{ padding: '14px 18px', borderBottom: '1px solid var(--glass-border)', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <h3 style={{ fontSize: 14, fontWeight: 600, color: 'var(--text-primary)', margin: 0 }}>Node Inspector</h3>
        <button onClick={onClose} className="icon-btn" style={{ padding: 4 }} aria-label="Close Inspector">
          <X style={{ width: 16, height: 16 }} />
        </button>
      </div>

      <div style={{ flex: 1, overflowY: 'auto', padding: 18, display: 'flex', flexDirection: 'column', gap: 20 }}>
        {/* Node Name */}
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 6 }}>
            <span className="badge badge-info">{node.type || node.label || 'Service Node'}</span>
          </div>
          <h2 style={{ fontSize: 18, fontWeight: 700, color: 'var(--text-primary)', wordBreak: 'break-all', margin: 0 }}>
            {node.name || node.id}
          </h2>
          <p style={{ fontSize: 11, fontFamily: 'JetBrains Mono, monospace', color: 'var(--text-tertiary)', marginTop: 4, wordBreak: 'break-all' }}>
            ID: {node.id}
          </p>
        </div>

        {/* Source File */}
        {filePath && (
          <div>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 8 }}>
              <h4 style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-secondary)', display: 'flex', alignItems: 'center', gap: 6, margin: 0 }}>
                <FileCode style={{ width: 14, height: 14, color: 'var(--accent-hover)' }} />
                Source Location
              </h4>
              <button
                onClick={handleCopyPath}
                className="icon-btn"
                style={{ padding: '3px 8px', fontSize: 11 }}
                title="Copy Filepath"
                aria-label="Copy Filepath"
              >
                {copied ? <Check style={{ width: 12, height: 12, color: 'var(--emerald)' }} /> : <Copy style={{ width: 12, height: 12 }} />}
                <span>{copied ? 'Copied' : 'Copy'}</span>
              </button>
            </div>
            <div style={{ background: 'var(--glass-bg)', padding: 10, borderRadius: 'var(--radius-md)', border: '1px solid var(--glass-border)' }}>
              <p style={{ fontSize: 12, fontFamily: 'JetBrains Mono, monospace', color: 'var(--text-primary)', wordBreak: 'break-all', margin: 0 }}>
                {filePath}
              </p>
              {node.lineNumbers && (
                <p style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 4 }}>Lines: {node.lineNumbers}</p>
              )}
            </div>
          </div>
        )}

        {/* Incoming */}
        <div>
          <h4 style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-secondary)', marginBottom: 8, display: 'flex', alignItems: 'center', gap: 6 }}>
            <ArrowLeft style={{ width: 14, height: 14, color: 'var(--emerald)' }} />
            Incoming Callers ({incoming.length})
          </h4>
          {incoming.length === 0 ? (
            <p style={{ fontSize: 11, color: 'var(--text-muted)', fontStyle: 'italic' }}>No incoming dependencies</p>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
              {incoming.map((item: any, i: number) => (
                <button
                  key={i}
                  onClick={() => onSelectRelatedNode(item.id || item.name)}
                  style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '7px 10px', borderRadius: 'var(--radius-sm)', background: 'var(--glass-bg)', border: '1px solid var(--glass-border)', fontSize: 12, color: 'var(--text-primary)', cursor: 'pointer', textAlign: 'left', width: '100%' }}
                  className="nav-item"
                >
                  <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{item.name || item.id}</span>
                  <span className="badge badge-info" style={{ fontSize: 10 }}>{item.type || 'CALLS'}</span>
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Outgoing */}
        <div>
          <h4 style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-secondary)', marginBottom: 8, display: 'flex', alignItems: 'center', gap: 6 }}>
            <ArrowRight style={{ width: 14, height: 14, color: 'var(--cyan)' }} />
            Outgoing Calls ({outgoing.length})
          </h4>
          {outgoing.length === 0 ? (
            <p style={{ fontSize: 11, color: 'var(--text-muted)', fontStyle: 'italic' }}>No outgoing dependencies</p>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
              {outgoing.map((item: any, i: number) => (
                <button
                  key={i}
                  onClick={() => onSelectRelatedNode(item.id || item.name)}
                  style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '7px 10px', borderRadius: 'var(--radius-sm)', background: 'var(--glass-bg)', border: '1px solid var(--glass-border)', fontSize: 12, color: 'var(--text-primary)', cursor: 'pointer', textAlign: 'left', width: '100%' }}
                  className="nav-item"
                >
                  <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{item.name || item.id}</span>
                  <span className="badge badge-success" style={{ fontSize: 10 }}>{item.type || 'CALLS'}</span>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Footer Action */}
      <div style={{ padding: 14, borderTop: '1px solid var(--glass-border)', background: 'rgba(8, 12, 24, 0.4)' }}>
        <button
          onClick={() => onRunImpact(node.name || node.label || node.id)}
          className="btn-primary"
          style={{ width: '100%', justifyContent: 'center', fontSize: 13, padding: '9px 16px' }}
        >
          <Play style={{ width: 14, height: 14 }} />
          Calculate Blast Radius
        </button>
      </div>
    </div>
  );
};

export default NodeInspector;


