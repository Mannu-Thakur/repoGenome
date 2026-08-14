import React, { useState } from 'react';
import { Citation } from './CitationDrawer';
import { MarkdownRenderer } from '../common/MarkdownRenderer';
import { Sparkles, User, ChevronRight, FileCode } from 'lucide-react';

export type IntentType = 'ARCHITECTURE' | 'IMPACT' | 'RISK' | 'GENERAL';

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  intent?: IntentType;
  confidence?: number;
  citations?: Citation[];
  uncertainties?: string[];
}

interface MessageItemProps {
  message: ChatMessage;
  onCitationClick: (citation: Citation) => void;
}

export const MessageItem: React.FC<MessageItemProps> = ({ message, onCitationClick }) => {
  const isUser = message.role === 'user';
  const [showGraphEvidence, setShowGraphEvidence] = useState(false);

  return (
    <div style={{ padding: '6px 0', display: 'flex', justifyContent: isUser ? 'flex-end' : 'flex-start' }} className="animate-fade-in">
      <div style={{ maxWidth: '85%', display: 'flex', gap: 12, flexDirection: isUser ? 'row-reverse' : 'row' }}>
        
        {/* Sleek Minimal Avatar Badge */}
        <div
          style={{
            width: 30,
            height: 30,
            borderRadius: 'var(--radius-md, 8px)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            flexShrink: 0,
            background: isUser ? 'var(--accent)' : 'var(--glass-bg-hover)',
            border: '1px solid var(--glass-border)',
            boxShadow: 'var(--glass-shadow)',
            color: isUser ? '#ffffff' : 'var(--text-secondary)'
          }}
        >
          {isUser ? <User style={{ width: 14, height: 14 }} /> : <Sparkles style={{ width: 14, height: 14 }} />}
        </div>

        {/* Glassmorphic Message Content Bubble */}
        <div style={{ flex: 1, minWidth: 0 }}>
          <div
            style={{
              padding: '12px 16px',
              borderRadius: isUser ? '14px 4px 14px 14px' : '4px 14px 14px 14px',
              background: isUser
                ? 'var(--glass-bg-active)'
                : 'var(--bg-surface-elevated)',
              backdropFilter: 'blur(16px)',
              WebkitBackdropFilter: 'blur(16px)',
              border: '1px solid var(--glass-border)',
              boxShadow: 'var(--glass-shadow)',
              color: 'var(--text-primary)',
              fontSize: 13,
              lineHeight: 1.65
            }}
          >
            {/* Formatted Markdown Content */}
            <MarkdownRenderer content={message.content} />

            {/* AI Assistant Sources & Evidence */}
            {!isUser && (
              <div style={{ marginTop: 12, display: 'flex', flexDirection: 'column', gap: 10 }}>
                {/* Citations / Sources */}
                {message.citations && message.citations.length > 0 && (
                  <div style={{ paddingTop: 10, borderTop: '1px solid var(--glass-border)' }}>
                    <div style={{ fontSize: 10, fontWeight: 700, color: 'var(--text-tertiary)', textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: 8 }}>
                      Verified Code References
                    </div>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                      {message.citations.map((cit) => (
                        <button
                          key={cit.id}
                          onClick={() => onCitationClick(cit)}
                          className="btn-ghost"
                          style={{
                            fontSize: 11,
                            padding: '4px 10px',
                            borderRadius: 'var(--radius-sm)',
                            background: 'var(--glass-bg)',
                            borderColor: 'var(--glass-border)',
                            color: 'var(--accent)',
                            gap: 6
                          }}
                        >
                          <FileCode style={{ width: 12, height: 12, color: 'var(--emerald)' }} />
                          <span>{cit.sourcePath.split('/').pop()}{cit.lineNumber ? `:${cit.lineNumber}` : ''}</span>
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                {/* Graph Evidence Expander */}
                {message.citations?.some((c) => c.graphPath) && (
                  <div style={{ paddingTop: 6, borderTop: '1px solid var(--glass-border)' }}>
                    <button
                      onClick={() => setShowGraphEvidence(!showGraphEvidence)}
                      style={{
                        background: 'transparent',
                        border: 'none',
                        fontSize: 11,
                        fontWeight: 600,
                        color: 'var(--accent)',
                        cursor: 'pointer',
                        display: 'flex',
                        alignItems: 'center',
                        gap: 4,
                        padding: 0
                      }}
                    >
                      <ChevronRight style={{ width: 13, height: 13, transform: showGraphEvidence ? 'rotate(90deg)' : 'none', transition: 'transform 0.2s' }} />
                      <span>{showGraphEvidence ? 'Hide Dependency Path' : 'Show Dependency Reasoning Path'}</span>
                    </button>
                    {showGraphEvidence && (
                      <div
                        style={{
                          marginTop: 6,
                          padding: '8px 12px',
                          borderRadius: 'var(--radius-sm)',
                          background: 'var(--bg-base)',
                          border: '1px solid var(--glass-border)',
                          fontSize: 11,
                          fontFamily: 'JetBrains Mono, monospace',
                          color: 'var(--emerald)'
                        }}
                      >
                        {message.citations.find((c) => c.graphPath)?.graphPath?.nodes.join(' → ')}
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default MessageItem;
