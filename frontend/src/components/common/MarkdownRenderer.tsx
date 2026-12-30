import React, { useState } from 'react';
import { Copy, Check } from 'lucide-react';

interface MarkdownRendererProps {
  content: string;
  className?: string;
}

export const MarkdownRenderer: React.FC<MarkdownRendererProps> = ({ content, className = '' }) => {
  const [copiedIndex, setCopiedIndex] = useState<number | null>(null);

  const [copyError, setCopyError] = useState<number | null>(null);
  const timeout = React.useRef<ReturnType<typeof setTimeout>>();
  React.useEffect(() => () => clearTimeout(timeout.current), []);

  const handleCopy = async (code: string, index: number) => {
    try {
      await navigator.clipboard.writeText(code);
      setCopiedIndex(index);
      setCopyError(null);
    } catch {
      setCopiedIndex(null);
      setCopyError(index);
    }
    clearTimeout(timeout.current);
    timeout.current = setTimeout(() => {
      setCopiedIndex(null);
      setCopyError(null);
    }, 2000);
  };

  // Helper to parse inline formatting (bold, italic, inline code, links)
  const parseInline = (text: string): React.ReactNode[] => {
    const regex = /(`[^`]+`|\*\*[^*]+\*\*|(?<!\w)_[^_]+_(?!\w)|\*[^*]+\*|\[[^\]]+\]\([^)]+\))/g;
    const parts = text.split(regex);

    return parts.map((part, i) => {
      if (!part) return null;

      // Inline Code: `code`
      if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
        const codeText = part.slice(1, -1);
        return (
          <code
            key={i}
            style={{
              fontFamily: 'JetBrains Mono, monospace',
              fontSize: '0.85em',
              padding: '2px 6px',
              borderRadius: 'var(--radius-sm, 4px)',
              background: 'var(--glass-bg-hover)',
              border: '1px solid var(--glass-border)',
              color: 'var(--accent)',
              wordBreak: 'break-word'
            }}
          >
            {codeText}
          </code>
        );
      }

      // Bold: **text**
      if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
        return (
          <strong key={i} style={{ fontWeight: 700, color: 'var(--text-primary)' }}>
            {part.slice(2, -2)}
          </strong>
        );
      }

      // Italic: *text* or _text_
      if ((part.startsWith('*') && part.endsWith('*') && part.length > 2) ||
          (part.startsWith('_') && part.endsWith('_') && part.length > 2)) {
        return (
          <em key={i} style={{ fontStyle: 'italic', color: 'var(--text-secondary)' }}>
            {part.slice(1, -1)}
          </em>
        );
      }

      // Link: [text](url)
      const linkMatch = part.match(/^\[([^\]]+)\]\(([^)]+)\)$/);
      if (linkMatch) {
        const href = linkMatch[2].trim();
        // Prevent javascript: and protocol-relative // XSS/open-redirect vectors
        const isSafeUrl =
          /^https?:\/\//i.test(href) ||
          (/^\/(?![\\/])/.test(href) && !/[\s\\]/.test(href)) ||
          href.startsWith('#');
        return (
          <a
            key={i}
            href={isSafeUrl ? href : '#'}
            target={isSafeUrl && href.startsWith('http') ? "_blank" : undefined}
            rel={isSafeUrl && href.startsWith('http') ? "noopener noreferrer" : undefined}
            style={{
              color: 'var(--accent)',
              textDecoration: 'underline',
              textUnderlineOffset: '3px'
            }}
          >
            {linkMatch[1]}
          </a>
        );
      }

      return part;
    });
  };

  // Split into blocks: code blocks ``` vs regular lines / paragraphs / lists
  const renderBlocks = () => {
    if (!content) return null;

    const blockRegex = /(```[\s\S]*?```)/g;
    const blocks = content.split(blockRegex);

    return blocks.map((block, bIdx) => {
      if (!block) return null;

      // Code block ```lang ... ```
      if (block.startsWith('```') && block.endsWith('```')) {
        const firstLineEnd = block.indexOf('\n');
        const lang = firstLineEnd !== -1 ? block.slice(3, firstLineEnd).trim() : '';
        const code = firstLineEnd !== -1 ? block.slice(firstLineEnd + 1, -3) : block.slice(3, -3);
        const isCopied = copiedIndex === bIdx;

        return (
          <div
            key={bIdx}
            style={{
              margin: '10px 0',
              borderRadius: 'var(--radius-md, 8px)',
              background: 'var(--bg-deep)',
              border: '1px solid var(--glass-border)',
              backdropFilter: 'blur(12px)',
              overflow: 'hidden'
            }}
          >
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '6px 12px',
                background: 'var(--bg-base)',
                borderBottom: '1px solid var(--glass-border)',
                fontSize: 11,
                color: 'var(--text-tertiary)',
                fontFamily: 'JetBrains Mono, monospace'
              }}
            >
              <span>{lang || 'code'}</span>
              <button
                onClick={() => handleCopy(code, bIdx)}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 4,
                  background: 'transparent',
                  border: 'none',
                  color: isCopied ? 'var(--emerald)' : 'var(--text-tertiary)',
                  cursor: 'pointer',
                  fontSize: 11
                }}
              >
                {isCopied ? <Check style={{ width: 12, height: 12 }} /> : <Copy style={{ width: 12, height: 12 }} />}
                {isCopied ? 'Copied' : copyError === bIdx ? 'Copy failed' : 'Copy'}
              </button>
            </div>
            <pre
              style={{
                margin: 0,
                padding: '12px 14px',
                fontSize: 12,
                fontFamily: 'JetBrains Mono, monospace',
                lineHeight: 1.5,
                color: 'var(--text-primary)',
                overflowX: 'auto'
              }}
            >
              <code>{code}</code>
            </pre>
          </div>
        );
      }

      // Regular text block: split into lines and parse
      const lines = block.split('\n');
      return (
        <div key={bIdx} style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
          {lines.map((line, lIdx) => {
            const trimmed = line.trim();
            if (!trimmed) return <div key={lIdx} style={{ height: 4 }} />;

            // Header ## or ###
            if (line.startsWith('# ')) {
              return <h1 key={lIdx} style={{ fontSize: 18, fontWeight: 700, margin: '8px 0 4px', color: 'var(--text-primary)' }}>{parseInline(line.slice(2))}</h1>;
            }
            if (line.startsWith('## ')) {
              return <h2 key={lIdx} style={{ fontSize: 16, fontWeight: 700, margin: '6px 0 3px', color: 'var(--text-primary)' }}>{parseInline(line.slice(3))}</h2>;
            }
            if (line.startsWith('### ')) {
              return <h3 key={lIdx} style={{ fontSize: 14, fontWeight: 600, margin: '4px 0 2px', color: 'var(--text-primary)' }}>{parseInline(line.slice(4))}</h3>;
            }

            // Bullet list - or *
            if (line.startsWith('- ') || line.startsWith('* ')) {
              return (
                <div key={lIdx} style={{ display: 'flex', alignItems: 'flex-start', gap: 8, marginLeft: 8 }}>
                  <span style={{ color: 'var(--accent, #60a5fa)', marginTop: 4, fontSize: 10 }}>•</span>
                  <span>{parseInline(line.slice(2))}</span>
                </div>
              );
            }

            return <p key={lIdx} style={{ margin: 0, lineHeight: 1.55 }}>{parseInline(line)}</p>;
          })}
        </div>
      );
    });
  };

  return <div className={`markdown-body ${className}`}>{renderBlocks()}</div>;
};

export default MarkdownRenderer;
