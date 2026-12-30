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
      <div className="chat-message" style={{ display: 'flex', flexDirection: isUser ? 'row-reverse' : 'row' }}>
        
        {/* Skeuomorphic Extruded Avatar Badge */}
        <div
          className="skeuo-icon-plate"
          style={{
            width: 34,
            height: 34,
            borderRadius: 12,
            background: isUser
              ? 'linear-gradient(135deg, #38bdf8, #0284c7)'
              : 'linear-gradient(135deg, #222c38, #141b24)',
            color: isUser ? '#ffffff' : '#38bdf8',
            flexShrink: 0
          }}
        >
          {isUser ? <User style={{ width: 16, height: 16 }} /> : <Sparkles style={{ width: 16, height: 16 }} />}
        </div>

        {/* Skeuomorphic Message Content Bubble */}
        <div style={{ flex: 1, minWidth: 0 }}>
          <div
            className="skeuo-card chat-bubble"
            style={{
              borderRadius: isUser ? '20px 6px 20px 20px' : '6px 20px 20px 20px',
              background: isUser
                ? 'linear-gradient(145deg, #0284c7 0%, #0369a1 100%)'
                : 'linear-gradient(145deg, #161e27 0%, #0d131a 100%)',
              color: '#f8fafc',
              fontSize: 13,
              fontWeight: 450,
              lineHeight: 1.65
            }}
          >
            {/* Formatted Markdown Content */}
            <MarkdownRenderer content={message.content} />

            {/* AI Assistant Sources & Evidence */}
            {!isUser && !!message.citations?.length && (
              <div style={{ marginTop: 14, display: 'flex', flexDirection: 'column', gap: 10 }}>
                {/* Citations / Sources */}
                {message.citations && message.citations.length > 0 && (
                  <div style={{ paddingTop: 12, borderTop: '1px solid rgba(255, 255, 255, 0.08)' }}>
                    <div style={{ fontSize: 10, fontWeight: 700, color: '#38bdf8', textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: 8 }}>
                      Verified Code References
                    </div>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                      {message.citations.map((cit) => (
                        <button
                          key={cit.id}
                          onClick={() => onCitationClick(cit)}
                          className="skeuo-btn chat-reference"
                          style={{
                            fontSize: 11,
                            padding: '5px 11px',
                            borderRadius: 10,
                            color: '#7dd3fc'
                          }}
                        >
                          <FileCode style={{ width: 13, height: 13, color: '#34d399' }} />
                          <span>{(cit.sourcePath || cit.file || 'Source').split('/').pop()}{(cit.lineNumber || cit.startLine) ? `:${cit.lineNumber || cit.startLine}` : ''}</span>
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                {/* Graph Evidence Expander */}
                {message.citations?.some((c) => c.graphPath) && (
                  <div style={{ paddingTop: 8, borderTop: '1px solid rgba(255, 255, 255, 0.05)' }}>
                    <button
                      aria-expanded={showGraphEvidence}
                      onClick={() => setShowGraphEvidence(!showGraphEvidence)}
                      style={{
                        background: 'transparent',
                        border: 'none',
                        fontSize: 11,
                        fontWeight: 600,
                        color: '#38bdf8',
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
                        className="skeuo-slot"
                        style={{
                          marginTop: 8,
                          padding: '10px 14px',
                          borderRadius: 12,
                          fontSize: 11,
                          fontFamily: 'JetBrains Mono, monospace',
                          color: '#34d399'
                        }}
                      >
                        {message.citations.find((c) => c.graphPath)?.graphPath?.nodes?.join(' → ') ?? 'Direct Reference'}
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
