import React, { useState } from 'react';
import { Copy, Check } from 'lucide-react';

interface CodeViewerProps {
  code: string;
  language?: string;
  lineNumbers?: boolean;
  highlightLines?: [number, number];
  startLine?: number;
}

export const CodeViewer: React.FC<CodeViewerProps> = ({ 
  code, 
  language = 'javascript', 
  lineNumbers = true,
  highlightLines,
  startLine = 1 
}) => {
  const [copied, setCopied] = useState<boolean>(false);
  const safeCode = code || '';
  const lines = safeCode.split('\n');

  const handleCopy = () => {
    try {
      if (navigator && navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(safeCode);
      } else {
        const textarea = document.createElement('textarea');
        textarea.value = safeCode;
        document.body.appendChild(textarea);
        textarea.select();
        document.execCommand('copy');
        document.body.removeChild(textarea);
      }
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Ignore copy error
    }
  };

  return (
    <div style={{ background: 'var(--bg-deep)', border: '1px solid var(--glass-border)', borderRadius: 'var(--radius-md)', overflow: 'hidden' }}>
      <div style={{ padding: '8px 14px', background: 'var(--bg-base)', borderBottom: '1px solid var(--glass-border)', display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: 12, color: 'var(--text-tertiary)' }}>
        <span style={{ fontFamily: 'JetBrains Mono, monospace', fontWeight: 600 }}>{language.toUpperCase()}</span>
        <button
          onClick={handleCopy}
          className="icon-btn"
          style={{ padding: '3px 8px', fontSize: 11 }}
          title="Copy Code"
          aria-label="Copy Code"
        >
          {copied ? <Check style={{ width: 12, height: 12, color: 'var(--emerald)' }} /> : <Copy style={{ width: 12, height: 12 }} />}
          <span>{copied ? 'Copied' : 'Copy'}</span>
        </button>
      </div>
      <div style={{ overflowX: 'auto', padding: 14, fontSize: 12 }}>
        <pre style={{ fontFamily: 'JetBrains Mono, monospace', color: 'var(--text-primary)', margin: 0 }}>
          <code>
            {lines.map((line, i) => {
              const currentLineNumber = startLine + i;
              const isHighlighted = highlightLines 
                ? currentLineNumber >= highlightLines[0] && currentLineNumber <= highlightLines[1]
                : false;
                
              return (
                <div 
                  key={i} 
                  style={{
                    display: 'flex',
                    background: isHighlighted ? 'rgba(59, 130, 246, 0.15)' : 'transparent',
                    borderLeft: isHighlighted ? '2px solid var(--accent)' : '2px solid transparent',
                    paddingLeft: 4
                  }}
                >
                  {lineNumbers && (
                    <span style={{ width: 32, userSelect: 'none', textAlign: 'right', marginRight: 16, color: 'var(--text-muted)' }}>
                      {currentLineNumber}
                    </span>
                  )}
                  <span>{line || ' '}</span>
                </div>
              );
            })}
          </code>
        </pre>
      </div>
    </div>
  );
};

