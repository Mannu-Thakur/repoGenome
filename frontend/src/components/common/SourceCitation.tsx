import React, { useState } from 'react';
import { FileCode2 } from 'lucide-react';
import { CodeViewer } from './CodeViewer';
import { Modal } from './Modal';

interface SourceCitationProps {
  filePath: string;
  startLine?: number;
  endLine?: number;
  code?: string;
}

export const SourceCitation: React.FC<SourceCitationProps> = ({ filePath, startLine, endLine, code }) => {
  const [isViewerOpen, setIsViewerOpen] = useState(false);

  const displayName = startLine && endLine
    ? `${filePath}:${startLine}-${endLine}`
    : startLine
    ? `${filePath}:${startLine}`
    : filePath;

  const safePath = filePath || 'src/file.ts';
  const ext = safePath.split('.').pop()?.toLowerCase() || '';
  const detectedLang = ext === 'py' ? 'python' : (ext === 'java' ? 'java' : (ext === 'go' ? 'go' : (ext === 'cpp' || ext === 'h' ? 'cpp' : (ext === 'json' ? 'json' : (ext === 'css' ? 'css' : 'typescript')))));

  return (
    <>
      <button
        onClick={() => setIsViewerOpen(true)}
        style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: 6,
          padding: '4px 10px',
          borderRadius: 'var(--radius-md)',
          background: 'var(--bg-base)',
          border: '1px solid var(--glass-border)',
          color: 'var(--text-secondary)',
          fontSize: 12,
          fontWeight: 500,
          cursor: 'pointer',
          transition: 'all 0.2s ease'
        }}
        className="hover:border-accent"
      >
        <FileCode2 style={{ width: 14, height: 14, color: 'var(--accent)' }} />
        <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', maxWidth: 220 }}>{displayName}</span>
      </button>

      {/* CodeViewer Modal/Drawer */}
      <Modal isOpen={isViewerOpen} onClose={() => setIsViewerOpen(false)} title={filePath}>
        <CodeViewer 
          code={code || '// Code content not loaded\n'} 
          language={detectedLang}
          highlightLines={startLine && endLine ? [startLine, endLine] : undefined}
          startLine={startLine}
        />
      </Modal>
    </>
  );
};
