import React, { useState, useEffect, useRef } from 'react';
import ChatContainer from '../components/ai/ChatContainer';
import Logo from '../components/common/Logo';
import useAppStore from '../store/useAppStore';
import { createChatSession, listChatSessions, getChatMessages, sendMessage, deleteChatSession } from '../api/ai';
import { getRepositoryMetrics } from '../api/repos';
import { Sparkles, GitBranch, Cpu, FileCode2, Zap, ShieldAlert, Activity, Plus, MessageSquare, Trash2 } from 'lucide-react';

const AiAssistantView: React.FC = () => {
  const activeRepository = useAppStore((state) => state.activeRepository);
  const conversation = useRef(0);
  const listRequest = useRef(0);
  const [contextOpen, setContextOpen] = useState(false);
  const [chatError, setChatError] = useState('');

  const [messages, setMessages] = useState<any[]>([]);
  const [isTyping, setIsTyping] = useState<boolean>(false);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [sessions, setSessions] = useState<Array<{ session_id: string; title?: string }>>([]);
  const [loadingHistory, setLoadingHistory] = useState<boolean>(false);
  const [metrics, setMetrics] = useState<any>({ symbols: 0, files: 0, apis: 0, risks: 0 });
  const [loadingMetrics, setLoadingMetrics] = useState<boolean>(false);

  const makeWelcomeMessage = (repoId: string, repoName: string) => ({
    id: `init_welcome_${repoId}`,
    role: 'assistant' as const,
    content: `Connected to **${repoName}**. Ask about architecture, blast radius, authentication, or API contracts.`,
    timestamp: new Date().toISOString()
  });

  const refreshSessions = (repoId: string) => {
    const request = ++listRequest.current;
    listChatSessions(repoId, 20)
      .then((list) => {
        if (request === listRequest.current && Array.isArray(list)) {
          const normalized = list
            .map((s: any) => ({
              session_id: String(s.session_id || s.id || ''),
              title: s.title || 'Architecture Chat',
            }))
            .filter((s) => s.session_id);
          setSessions(normalized);
        }
      })
      .catch(() => {});
  };

  const handleSelectSession = async (targetSessionId: string) => {
    if (!activeRepository?.id) return;
    const request = ++conversation.current;
    setContextOpen(false);
    setIsTyping(false);
    setChatError('');
    setMessages([]);
    setSessionId(targetSessionId);
    setLoadingHistory(true);
    try {
      const history = await getChatMessages(targetSessionId, 100);
      if (request !== conversation.current) return;
      if (Array.isArray(history) && history.length > 0) {
        setMessages(
          history.map((m) => ({
            id: m.id,
            role: m.role === 'user' ? 'user' : 'assistant',
            content: m.content,
            timestamp: m.created_at || new Date().toISOString(),
          }))
        );
      } else {
        setMessages([makeWelcomeMessage(activeRepository.id, activeRepository.name)]);
      }
    } catch {
      if (request === conversation.current) setChatError('Could not load chat history. Select the session again to retry.');
    } finally {
      if (request === conversation.current) setLoadingHistory(false);
    }
  };

  const handleNewChat = () => {
    conversation.current++;
    setContextOpen(false);
    setChatError('');
    setLoadingHistory(false);
    setIsTyping(false);
    setSessionId(null);
    if (activeRepository) {
      setMessages([makeWelcomeMessage(activeRepository.id, activeRepository.name)]);
    }
  };

  const handleDeleteSession = async (targetSessionId: string, e: React.MouseEvent) => {
    e.stopPropagation();
    const request = conversation.current;
    try {
      await deleteChatSession(targetSessionId);
      listRequest.current++;
      setSessions((prev) => prev.filter((s) => s.session_id !== targetSessionId));
      if (request === conversation.current && sessionId === targetSessionId) {
        handleNewChat();
      }
    } catch {
      if (request === conversation.current) setChatError('Could not delete this session. Please retry.');
    }
  };

  // Load live repository metrics from backend API
  useEffect(() => {
    let isMounted = true;
    if (activeRepository?.id) {
      setLoadingMetrics(true);
      getRepositoryMetrics(activeRepository.id)
        .then((data) => {
          if (isMounted && data) {
            setMetrics({
              symbols: data.symbols || 0,
              files: data.files || 0,
              apis: data.apis || 0,
              risks: data.risks || 0
            });
          }
        })
        .catch(() => {})
        .finally(() => {
          if (isMounted) setLoadingMetrics(false);
        });
    }
    return () => { isMounted = false; };
  }, [activeRepository?.id]);

  // Welcome message & reset on repo change
  useEffect(() => {
    if (activeRepository) {
      setSessionId(null);
      setSessions([]);
      setMessages([makeWelcomeMessage(activeRepository.id, activeRepository.name)]);
      refreshSessions(activeRepository.id);
    }
  }, [activeRepository?.id]);


  const handleSendMessage = async (userText: string) => {
    if (loadingHistory || isTyping) return;
    const request = conversation.current;
    setChatError('');
    const userMsg = {
      id: String(Date.now()),
      role: 'user' as const,
      content: userText,
      timestamp: new Date().toISOString()
    };
    setMessages((prev) => [...prev, userMsg]);
    setIsTyping(true);

    if (!activeRepository?.id) {
      setTimeout(() => {
        if (request !== conversation.current) return;
        setMessages((prev) => [...prev, {
          id: String(Date.now() + 1),
          role: 'assistant' as const,
          content: "Please select or connect a repository in the workspace header before querying the AI engine.",
          confidence: 0,
          citations: [],
          timestamp: new Date().toISOString()
        }]);
        setIsTyping(false);
      }, 400);
      return;
    }

    const repoId = activeRepository.id;

    try {
      let activeSessionId = sessionId;
      if (!activeSessionId) {
        const sessionRes: any = await createChatSession(repoId);
        if (request !== conversation.current) return;
        activeSessionId = sessionRes?.session_id || sessionRes?.id || null;
        if (activeSessionId) {
          setSessionId(activeSessionId);
          refreshSessions(repoId);
        }
      }

      if (!activeSessionId) {
        throw new Error("Failed to initialize session");
      }

      const response = await sendMessage(activeSessionId, userText, repoId);
      if (request !== conversation.current) return;
      const botMsg = {
        id: String(Date.now() + 1),
        role: 'assistant' as const,
        content: response.answer || 'No answer was returned.',
        confidence: typeof response.confidence === 'number'
          ? Math.round(response.confidence <= 1 ? response.confidence * 100 : response.confidence)
          : undefined,
        citations: response.citations,
        timestamp: new Date().toISOString()
      };
      setMessages((prev) => [...prev, botMsg]);
    } catch {
      if (request !== conversation.current) return;
      const errorMsg = {
        id: String(Date.now() + 1),
        role: 'assistant' as const,
        content: `Could not connect to AI service. Please verify backend state.`,
        confidence: 0,
        citations: [],
        timestamp: new Date().toISOString()
      };
      setMessages((prev) => [...prev, errorMsg]);
    } finally {
      if (request === conversation.current) setIsTyping(false);
    }
  };

  // Real-time active status logic
  const isEngineActive = !!activeRepository && (metrics.files > 0 || metrics.symbols > 0);
  const statusText = !activeRepository
    ? 'No Repository Selected'
    : isEngineActive
    ? 'Graph Engine Active'
    : 'Engine Standby';

  return (
    <div style={{ flex: 1, height: 'calc(100dvh - 96px)', maxHeight: 'calc(100dvh - 96px)', minHeight: 0, display: 'flex', gap: 18, width: '100%', maxWidth: 1440, margin: '0 auto', overflow: 'hidden' }} className="assistant-layout animate-fade-in">
      {/* Main Skeuomorphic Chat Panel */}
      <div
        className="skeuo-panel"
        style={{
          flex: '1 1 0%',
          minWidth: 0,
          display: 'flex',
          flexDirection: 'column',
          overflow: 'hidden',
          height: '100%',
          position: 'relative'
        }}
      >
        {/* Header Bar */}
        <div className="skeuo-header-plate">
          {/* Logo on Left */}
          <div style={{ display: 'flex', alignItems: 'center' }}>
            <Logo size="sm" />
            <button className="btn-ghost assistant-context-toggle" aria-expanded={contextOpen}
              aria-controls="assistant-context" onClick={() => setContextOpen(open => !open)}>
              {contextOpen ? 'Back to chat' : 'Sessions & details'}
            </button>
          </div>

          {/* Skeuomorphic Tactile Status LED Badge */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            {activeRepository && (
              <button
                onClick={handleNewChat}
                className="btn-ghost"
                style={{ fontSize: 11, padding: '4px 10px', display: 'inline-flex', alignItems: 'center', gap: 4 }}
                title="Start new chat session"
              >
                <Plus style={{ width: 12, height: 12 }} />
                New Chat
              </button>
            )}
            <div
              className="skeuo-status-badge"
              title={statusText}
            >
              <span
                className={`skeuo-led-lens ${isEngineActive ? 'skeuo-led-lens-active' : activeRepository ? 'skeuo-led-lens-warning' : 'skeuo-led-lens-danger'}`}
                style={{
                  animation: isEngineActive ? 'pulse-glow 1.8s ease-in-out infinite' : 'none'
                }}
              />
              <Sparkles style={{ width: 13, height: 13, color: isEngineActive ? '#34d399' : activeRepository ? '#fbbf24' : '#fb7185' }} />
              <span style={{ color: isEngineActive ? '#34d399' : activeRepository ? '#fbbf24' : '#fb7185' }}>
                {isEngineActive ? 'Active' : 'Standby'}
              </span>
            </div>
          </div>
        </div>

        {chatError && <div role="alert" style={{ padding: 12 }}>{chatError}</div>}
        {loadingHistory && <div role="status" style={{ padding: 12 }}>Loading conversation...</div>}
        {/* Chat Scroll & Input Area */}
        <div style={{ flex: 1, minHeight: 0, overflow: 'hidden', position: 'relative' }}>
          <ChatContainer key={conversation.current}
            loadingHistory={loadingHistory}
            messages={messages}
            isTyping={isTyping}
            onSendMessage={handleSendMessage}
          />
        </div>
      </div>

      {/* Right Sidebar - Active Context & Telemetry */}
      <div id="assistant-context" className={contextOpen ? 'open' : ''}>
        {/* Active Context Card */}
        <div
          className="skeuo-card"
          style={{
            padding: 18,
            display: 'flex',
            flexDirection: 'column'
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12 }}>
            <div className="skeuo-icon-plate" style={{ width: 26, height: 26, borderRadius: 8 }}>
              <GitBranch style={{ width: 14, height: 14, color: '#38bdf8' }} />
            </div>
            <h3 style={{ margin: 0, fontSize: 11, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', color: '#38bdf8' }}>Active Context</h3>
          </div>
          <div>
            <p style={{ fontSize: 14, fontWeight: 700, color: '#ffffff', marginBottom: 12, letterSpacing: '-0.01em', textShadow: '0 1px 2px rgba(0,0,0,0.5)' }}>
              {activeRepository?.name || 'No Repository'}
            </p>
            <div className="skeuo-slot" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: 12, padding: '9px 12px' }}>
              <span style={{ color: '#e2e8f0', fontWeight: 500 }}>Index State</span>
              <span className="skeuo-status-badge" style={{ fontSize: 10, padding: '3px 9px' }}>
                <span className={`skeuo-led-lens ${isEngineActive ? 'skeuo-led-lens-active' : 'skeuo-led-lens-danger'}`} style={{ width: 7, height: 7 }} />
                <span style={{ color: isEngineActive ? '#34d399' : '#fb7185' }}>{loadingMetrics ? 'Checking' : isEngineActive ? 'Indexed' : 'Standby'}</span>
              </span>
            </div>
          </div>
        </div>

        {/* Persisted Chat Sessions Card */}
        {activeRepository && sessions.length > 0 && (
          <div className="skeuo-card" style={{ padding: 14, display: 'flex', flexDirection: 'column', gap: 8, maxHeight: 165, overflowY: 'auto' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                <MessageSquare style={{ width: 13, height: 13, color: '#38bdf8' }} />
                <span style={{ fontSize: 11, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.06em', color: '#38bdf8' }}>
                  Sessions ({sessions.length})
                </span>
              </div>
              {loadingHistory && <span style={{ fontSize: 10, color: 'var(--text-muted)' }}>Loading...</span>}
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
              {sessions.map((s) => {
                const isSelected = s.session_id === sessionId;
                return (
                  <div
                    key={s.session_id}
                    style={{ display: 'flex', alignItems: 'center', gap: 4 }}
                  >
                    <button
                      onClick={() => handleSelectSession(s.session_id)}
                      style={{
                        flex: 1,
                        minWidth: 0,
                        textAlign: 'left',
                        fontSize: 11,
                        padding: '6px 9px',
                        borderRadius: 8,
                        border: isSelected ? '1px solid rgba(56, 189, 248, 0.5)' : '1px solid var(--glass-border)',
                        background: isSelected ? 'rgba(56, 189, 248, 0.14)' : 'rgba(15, 23, 42, 0.35)',
                        color: isSelected ? '#e0f2fe' : 'var(--text-secondary)',
                        cursor: 'pointer',
                        whiteSpace: 'nowrap',
                        overflow: 'hidden',
                        textOverflow: 'ellipsis',
                      }}
                      title={s.session_id}
                    >
                      {s.title || 'Architecture Chat'} ({s.session_id.slice(0, 6)})
                    </button>
                    <button
                      onClick={(e) => handleDeleteSession(s.session_id, e)}
                      className="btn-ghost"
                      style={{ padding: 5, borderRadius: 6, color: 'var(--text-muted)', flexShrink: 0 }}
                      title="Delete session"
                      aria-label="Delete session"
                    >
                      <Trash2 style={{ width: 12, height: 12 }} />
                    </button>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* Real-Time Telemetry Panel */}
        <div
          className="skeuo-card"
          style={{
            padding: 20,
            flex: 1,
            display: 'flex',
            flexDirection: 'column',
            overflowY: 'auto'
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 16 }}>
            <div className="skeuo-icon-plate" style={{ width: 26, height: 26, borderRadius: 8 }}>
              <Activity style={{ width: 14, height: 14, color: '#c084fc' }} />
            </div>
            <h3 style={{ margin: 0, fontSize: 11, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', color: '#c084fc' }}>Telemetry</h3>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <div className="skeuo-slot" style={{ padding: '12px 14px', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <div className="skeuo-icon-plate">
                  <Cpu style={{ width: 15, height: 15, color: '#22d3ee' }} />
                </div>
                <span style={{ fontSize: 12, fontWeight: 600, color: '#f8fafc' }}>AST Symbols</span>
              </div>
              <span style={{ fontSize: 14, fontWeight: 700, color: '#ffffff', fontFamily: 'JetBrains Mono, monospace', textShadow: '0 0 8px rgba(34, 211, 238, 0.4)' }}>
                {loadingMetrics ? '...' : metrics.symbols.toLocaleString()}
              </span>
            </div>

            <div className="skeuo-slot" style={{ padding: '12px 14px', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <div className="skeuo-icon-plate">
                  <FileCode2 style={{ width: 15, height: 15, color: '#38bdf8' }} />
                </div>
                <span style={{ fontSize: 12, fontWeight: 600, color: '#f8fafc' }}>Code Files</span>
              </div>
              <span style={{ fontSize: 14, fontWeight: 700, color: '#ffffff', fontFamily: 'JetBrains Mono, monospace', textShadow: '0 0 8px rgba(56, 189, 248, 0.4)' }}>
                {loadingMetrics ? '...' : metrics.files.toLocaleString()}
              </span>
            </div>

            <div className="skeuo-slot" style={{ padding: '12px 14px', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <div className="skeuo-icon-plate">
                  <Zap style={{ width: 15, height: 15, color: '#34d399' }} />
                </div>
                <span style={{ fontSize: 12, fontWeight: 600, color: '#f8fafc' }}>API Endpoints</span>
              </div>
              <span style={{ fontSize: 14, fontWeight: 700, color: '#ffffff', fontFamily: 'JetBrains Mono, monospace', textShadow: '0 0 8px rgba(52, 211, 153, 0.4)' }}>
                {loadingMetrics ? '...' : metrics.apis.toLocaleString()}
              </span>
            </div>

            <div className="skeuo-slot" style={{ padding: '12px 14px', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <div className="skeuo-icon-plate">
                  <ShieldAlert style={{ width: 15, height: 15, color: '#fbbf24' }} />
                </div>
                <span style={{ fontSize: 12, fontWeight: 600, color: '#f8fafc' }}>Risk Hotspots</span>
              </div>
              <span style={{ fontSize: 14, fontWeight: 700, color: '#ffffff', fontFamily: 'JetBrains Mono, monospace', textShadow: '0 0 8px rgba(251, 191, 36, 0.4)' }}>
                {loadingMetrics ? '...' : metrics.risks.toLocaleString()}
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default AiAssistantView;
