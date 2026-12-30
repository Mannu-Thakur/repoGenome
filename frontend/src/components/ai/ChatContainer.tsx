import React, { useState, useRef, useEffect } from 'react';
import { MessageItem, ChatMessage } from './MessageItem';
import { CitationDrawer, Citation } from './CitationDrawer';
import { PromptSuggestions } from './PromptSuggestions';
import { Send, Sparkles, Cpu } from 'lucide-react';

interface ChatContainerProps {
  messages?: ChatMessage[];
  isTyping?: boolean;
  loadingHistory?: boolean;
  onSendMessage?: (content: string) => void;
}

export const ChatContainer: React.FC<ChatContainerProps> = ({ 
  messages = [],
  loadingHistory = false,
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
    if (input.trim() && !isTyping && !loadingHistory) {
      onSendMessage(input.trim());
      setInput('');
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%', position: 'relative', overflow: 'hidden', background: 'transparent' }}>
      
      {/* Message List Area */}
      <div ref={messagesContainerRef} role="log" aria-label="Conversation" className="chat-messages" style={{ flex: 1, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: 16 }}>
        {messages.length === 0 ? (
          <div style={{ height: '100%', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', color: 'var(--text-tertiary)', textAlign: 'center', padding: '24px 20px', gap: 16 }}>
            {/* Skeuomorphic Extruded Metallic Sphere Icon */}
            <div
              className="skeuo-icon-plate"
              style={{
                width: 64,
                height: 64,
                borderRadius: 22,
                color: '#38bdf8'
              }}
            >
              <Sparkles style={{ width: 28, height: 28 }} />
            </div>
            <div>
              <h3 style={{ fontSize: 18, fontWeight: 700, color: 'var(--text-primary)', margin: 0, letterSpacing: '-0.02em', textShadow: '0 1px 2px rgba(0,0,0,0.6)' }}>
                RepoGenome AI
              </h3>
              <p style={{ fontSize: 13, color: 'var(--text-tertiary)', margin: '6px 0 0 0', maxWidth: 400, lineHeight: 1.5 }}>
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
              className="skeuo-slot"
              style={{
                display: 'flex',
                gap: 8,
                alignItems: 'center',
                padding: '10px 16px',
                borderRadius: '6px 16px 16px 16px'
              }}
            >
              <Cpu style={{ width: 14, height: 14, color: '#34d399' }} />
              <div style={{ display: 'flex', gap: 4, alignItems: 'center' }}>
                <span className="skeuo-led-lens skeuo-led-lens-active" style={{ width: 6, height: 6, animation: 'pulse-glow 1.4s ease-in-out infinite' }} />
                <span className="skeuo-led-lens skeuo-led-lens-active" style={{ width: 6, height: 6, animation: 'pulse-glow 1.4s ease-in-out 0.2s infinite' }} />
                <span className="skeuo-led-lens skeuo-led-lens-active" style={{ width: 6, height: 6, animation: 'pulse-glow 1.4s ease-in-out 0.4s infinite' }} />
              </div>
              <span style={{ fontSize: 12, color: 'var(--text-secondary)', marginLeft: 2, fontWeight: 500 }}>
                Reasoning graph...
              </span>
            </div>
          </div>
        )}
      </div>

      {/* Skeuomorphic Prompt Input Area */}
      <div
        className="chat-composer"
        style={{
          background: 'linear-gradient(180deg, rgba(15, 23, 42, 0) 0%, rgba(10, 15, 22, 0.9) 100%)',
          borderTop: '1px solid rgba(255, 255, 255, 0.04)'
        }}
      >
        {messages.length === 0 && !loadingHistory && !isTyping && (
          <PromptSuggestions onSelect={(prompt) => onSendMessage(prompt)} />
        )}
        
        <form onSubmit={handleSubmit}>
          <div className="skeuo-input-container">
            <input
              type="text"
              aria-label="Chat message"
              maxLength={4000}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about architecture, blast radius, or risks..."
              disabled={isTyping || loadingHistory}
              style={{
                width: '100%',
                paddingLeft: 20,
                paddingRight: 56,
                paddingTop: 14,
                paddingBottom: 14,
                fontSize: 13,
                fontWeight: 500,
                borderRadius: 9999,
                background: 'transparent',
                border: 'none',
                color: '#ffffff',
                outline: 'none',
                transition: 'all 0.25s cubic-bezier(0.16, 1, 0.3, 1)'
              }}
            />
            <button
              type="submit"
              aria-label="Send message"
              disabled={!input.trim() || isTyping || loadingHistory}
              className={`skeuo-btn ${input.trim() ? 'skeuo-btn-primary' : ''}`}
              style={{
                position: 'absolute',
                right: 6,
                width: 38,
                height: 38,
                borderRadius: 9999,
                padding: 0,
                cursor: input.trim() ? 'pointer' : 'not-allowed',
                opacity: input.trim() ? 1 : 0.4
              }}
            >
              <Send style={{ width: 15, height: 15 }} />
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
