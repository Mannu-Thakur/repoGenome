import React, { useState, useRef, useEffect } from 'react';
import { MessageItem, ChatMessage } from './MessageItem';
import { CitationDrawer, Citation } from './CitationDrawer';
import { PromptSuggestions } from './PromptSuggestions';
import { Send, Sparkles, Cpu } from 'lucide-react';

interface ChatContainerProps {
  messages?: ChatMessage[];
  isTyping?: boolean;
  onSendMessage?: (content: string) => void;
}

export const ChatContainer: React.FC<ChatContainerProps> = ({ 
  messages = [], 
  isTyping = false, 
  onSendMessage = () => {} 
}) => {
  const [input, setInput] = useState('');
  const [activeCitation, setActiveCitation] = useState<Citation | null>(null);
  const messagesContainerRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    if (messagesContainerRef.current) {
      messagesContainerRef.current.scrollTo({
        top: messagesContainerRef.current.scrollHeight,
        behavior: 'smooth'
      });
    }
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isTyping]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (input.trim() && !isTyping) {
      onSendMessage(input.trim());
      setInput('');
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%', position: 'relative', overflow: 'hidden', background: 'transparent' }}>
      
      {/* Message List Area */}
      <div ref={messagesContainerRef} style={{ flex: 1, overflowY: 'auto', padding: '24px 28px', display: 'flex', flexDirection: 'column', gap: 16 }}>
        {messages.length === 0 ? (
          <div style={{ height: '100%', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', color: 'var(--text-tertiary)', textAlign: 'center', padding: '24px 20px', gap: 14 }}>
            {/* Glowing Glass Icon Sphere */}
            <div
              style={{
                position: 'relative',
                width: 56,
                height: 56,
                borderRadius: 'var(--radius-lg, 18px)',
                background: 'linear-gradient(135deg, rgba(56, 189, 248, 0.2), rgba(139, 92, 246, 0.15))',
                border: '1px solid rgba(56, 189, 248, 0.35)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: 'var(--accent)',
                boxShadow: '0 0 30px rgba(56, 189, 248, 0.25), inset 0 1px 0 rgba(255, 255, 255, 0.25)',
                backdropFilter: 'blur(20px)'
              }}
            >
              <Sparkles style={{ width: 24, height: 24 }} />
            </div>
            <div>
              <h3 style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)', margin: 0, letterSpacing: '-0.02em' }}>
                RepoGenome AI
              </h3>
              <p style={{ fontSize: 13, color: 'var(--text-tertiary)', margin: '4px 0 0 0', maxWidth: 400 }}>
                Query codebase architecture, blast radius, or risk hotspots.
              </p>
            </div>
          </div>
        ) : (
          messages.map((msg) => (
            <MessageItem 
              key={msg.id} 
              message={msg} 
              onCitationClick={(citation) => setActiveCitation(citation)} 
            />
          ))
        )}
        
        {isTyping && (
          <div style={{ display: 'flex', justifyContent: 'flex-start', padding: '4px 0' }} className="animate-fade-in">
            <div
              style={{
                display: 'flex',
                gap: 8,
                alignItems: 'center',
                background: 'var(--glass-bg)',
                backdropFilter: 'blur(20px)',
                WebkitBackdropFilter: 'blur(20px)',
                padding: '10px 14px',
                borderRadius: '6px 14px 14px 14px',
                border: '1px solid var(--glass-border-hover)',
                boxShadow: 'var(--glass-shadow), 0 0 16px rgba(16, 185, 129, 0.15)'
              }}
            >
              <Cpu style={{ width: 14, height: 14, color: 'var(--emerald)' }} />
              <div style={{ display: 'flex', gap: 4, alignItems: 'center' }}>
                <div style={{ width: 5, height: 5, borderRadius: '50%', background: 'var(--emerald)', animation: 'pulse-glow 1.4s ease-in-out infinite' }} />
                <div style={{ width: 5, height: 5, borderRadius: '50%', background: 'var(--emerald)', animation: 'pulse-glow 1.4s ease-in-out 0.2s infinite' }} />
                <div style={{ width: 5, height: 5, borderRadius: '50%', background: 'var(--emerald)', animation: 'pulse-glow 1.4s ease-in-out 0.4s infinite' }} />
              </div>
              <span style={{ fontSize: 12, color: 'var(--text-secondary)', marginLeft: 2, fontWeight: 500 }}>
                Reasoning graph...
              </span>
            </div>
          </div>
        )}
      </div>

      {/* Glassmorphic Prompt Input Area */}
      <div
        style={{
          padding: '12px 20px 16px 20px',
          borderTop: '1px solid var(--glass-border)',
          background: 'var(--glass-bg)',
          backdropFilter: 'blur(24px) saturate(190%)',
          WebkitBackdropFilter: 'blur(24px) saturate(190%)',
          boxShadow: '0 -10px 30px -5px rgba(0, 0, 0, 0.25)'
        }}
      >
        {messages.length === 0 && (
          <PromptSuggestions onSelect={(prompt) => onSendMessage(prompt)} />
        )}
        
        <form onSubmit={handleSubmit}>
          <div style={{ position: 'relative', display: 'flex', alignItems: 'center' }}>
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about architecture, blast radius, or risks..."
              disabled={isTyping}
              className="glass-input"
              style={{
                width: '100%',
                paddingLeft: 16,
                paddingRight: 52,
                paddingTop: 12,
                paddingBottom: 12,
                fontSize: 13,
                borderRadius: 'var(--radius-md, 10px)',
                background: 'var(--bg-base)',
                border: '1px solid var(--glass-border-hover)',
                color: 'var(--text-primary)',
                boxShadow: 'inset 0 2px 4px rgba(0, 0, 0, 0.2)'
              }}
            />
            <button
              type="submit"
              disabled={!input.trim() || isTyping}
              style={{
                position: 'absolute',
                right: 6,
                width: 34,
                height: 34,
                borderRadius: 'var(--radius-sm, 7px)',
                background: input.trim()
                  ? 'linear-gradient(135deg, var(--accent), #0284c7)'
                  : 'rgba(255, 255, 255, 0.06)',
                color: input.trim() ? '#ffffff' : 'var(--text-muted)',
                border: input.trim() ? '1px solid rgba(255, 255, 255, 0.3)' : '1px solid transparent',
                cursor: input.trim() ? 'pointer' : 'not-allowed',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                transition: 'all var(--t-fast)',
                boxShadow: input.trim() ? '0 4px 14px rgba(14, 165, 233, 0.45)' : 'none'
              }}
            >
              <Send style={{ width: 14, height: 14 }} />
            </button>
          </div>
        </form>
      </div>

      <CitationDrawer 
        isOpen={!!activeCitation} 
        onClose={() => setActiveCitation(null)} 
        citation={activeCitation} 
      />
    </div>
  );
};

export default ChatContainer;
