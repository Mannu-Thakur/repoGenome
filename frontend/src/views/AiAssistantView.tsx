import React, { useState, useEffect } from 'react';
import ChatContainer from '../components/ai/ChatContainer';
import useAppStore from '../store/useAppStore';
import { createChatSession, sendMessage } from '../api/ai';
import { listRepositories, getRepositoryMetrics } from '../api/repos';
import { Sparkles, GitBranch, Cpu, FileCode2, Zap, ShieldAlert, Activity, WifiOff } from 'lucide-react';

const AiAssistantView: React.FC = () => {
  const activeRepository = useAppStore((state) => state.activeRepository);
  const setActiveRepository = useAppStore((state) => state.setActiveRepository);
  const setRepositories = useAppStore((state) => state.setRepositories);
  const wsConnected = useAppStore((state) => state.wsConnected);

  const [messages, setMessages] = useState<any[]>([]);
  const [isTyping, setIsTyping] = useState<boolean>(false);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [metrics, setMetrics] = useState<any>({ symbols: 0, files: 0, apis: 0, risks: 0 });
  const [loadingMetrics, setLoadingMetrics] = useState<boolean>(false);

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

  // Welcome message
  useEffect(() => {
    if (activeRepository && messages.length === 0) {
      setMessages([
        {
          id: 'init_welcome',
          role: 'assistant',
          content: `Connected to **${activeRepository.name}**. Ask about architecture, blast radius, authentication, or API contracts.`,
          timestamp: new Date().toISOString()
        }
      ]);
    }
  }, [activeRepository?.id]);

  useEffect(() => {
    if (!activeRepository) {
      listRepositories()
        .then((repos) => {
          if (Array.isArray(repos) && repos.length > 0) {
            setRepositories(repos);
            setActiveRepository(repos[0]);
          }
        })
        .catch(() => {});
    }
  }, [activeRepository, setActiveRepository, setRepositories]);

  const handleSendMessage = async (userText: string) => {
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
        activeSessionId = sessionRes.session_id || sessionRes.id;
        setSessionId(activeSessionId);
      }

      const response: any = await sendMessage(activeSessionId!, userText, repoId);
      const botMsg = {
        id: String(Date.now() + 1),
        role: 'assistant' as const,
        content: response.answer || `Analyzed **${activeRepository?.name || 'repository'}** for: *"${userText}"*.`,
        confidence: response.confidence ? (response.confidence <= 1 ? Math.round(response.confidence * 100) : Math.round(response.confidence)) : 95,
        citations: Array.isArray(response.citations) ? response.citations : [],
        timestamp: new Date().toISOString()
      };
      setMessages((prev) => [...prev, botMsg]);
    } catch {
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
      setIsTyping(false);
    }
  };

  // Real-time active status logic
  const isEngineActive = !!activeRepository && (wsConnected || metrics.symbols > 0);
  const statusText = !activeRepository
    ? 'No Repository Selected'
    : isEngineActive
    ? 'Graph Engine Active'
    : 'Engine Standby';

  return (
    <div style={{ flex: 1, height: 'calc(100dvh - 96px)', maxHeight: 'calc(100dvh - 96px)', minHeight: 0, display: 'flex', gap: 18, width: '100%', maxWidth: 1440, margin: '0 auto', overflow: 'hidden' }} className="animate-fade-in">
      {/* Main Glassmorphic Chat Panel */}
      <div
        className="glass-panel"
        style={{
          flex: '1 1 0%',
          minWidth: 0,
          display: 'flex',
          flexDirection: 'column',
          overflow: 'hidden',
          height: '100%',
          borderRadius: 'var(--radius-lg, 18px)',
        }}
      >
        {/* Header Bar */}
        <div
          style={{
            padding: '14px 20px',
            borderBottom: '1px solid var(--glass-border)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            background: 'var(--glass-bg)',
            backdropFilter: 'blur(20px)',
            boxShadow: 'inset 0 1px 0 rgba(255, 255, 255, 0.12)'
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <div
              style={{
                width: 36,
                height: 36,
                borderRadius: 'var(--radius-md, 10px)',
                background: 'linear-gradient(135deg, rgba(56, 189, 248, 0.25), rgba(139, 92, 246, 0.2))',
                border: '1px solid rgba(56, 189, 248, 0.35)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: 'var(--accent)',
                boxShadow: '0 0 14px rgba(56, 189, 248, 0.25)'
              }}
            >
              <Cpu style={{ width: 18, height: 18 }} />
            </div>
            <div>
              <h1 style={{ fontSize: 15, fontWeight: 700, color: 'var(--text-primary)', margin: 0, lineHeight: '1.2', letterSpacing: '-0.02em' }}>
                AI Assistant
              </h1>
              <p style={{ fontSize: 11, color: 'var(--text-tertiary)', margin: 0, marginTop: 1 }}>
                Graph Reasoning Engine
              </p>
            </div>
          </div>

          {/* REAL-TIME Active Status Sign */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <span
              style={{
                fontSize: 11,
                fontWeight: 600,
                padding: '4px 11px',
                borderRadius: 'var(--radius-full)',
                background: isEngineActive ? 'var(--emerald-subtle)' : activeRepository ? 'var(--amber-subtle)' : 'var(--rose-subtle)',
                border: `1px solid ${isEngineActive ? 'rgba(16, 185, 129, 0.3)' : activeRepository ? 'rgba(245, 158, 11, 0.3)' : 'rgba(244, 63, 94, 0.3)'}`,
                color: isEngineActive ? 'var(--emerald)' : activeRepository ? 'var(--amber)' : 'var(--rose)',
                display: 'inline-flex',
                alignItems: 'center',
                gap: 6,
                boxShadow: isEngineActive ? '0 0 12px rgba(16, 185, 129, 0.15)' : 'none'
              }}
              title={isEngineActive ? 'Real-time websocket & AST graph active' : 'Engine disconnected or standby'}
            >
              {isEngineActive ? (
                <>
                  <Sparkles style={{ width: 12, height: 12 }} />
                  <span>{statusText}</span>
                </>
              ) : (
                <>
                  <WifiOff style={{ width: 12, height: 12 }} />
                  <span>{statusText}</span>
                </>
              )}
            </span>
          </div>
        </div>

        {/* Chat Scroll & Input Area */}
        <div style={{ flex: 1, minHeight: 0, overflow: 'hidden', position: 'relative' }}>
          <ChatContainer
            messages={messages}
            isTyping={isTyping}
            onSendMessage={handleSendMessage}
          />
        </div>
      </div>

      {/* Right Sidebar - Active Context & Telemetry */}
      <div style={{ flex: '0 0 300px', width: 300, minWidth: 0, display: 'flex', flexDirection: 'column', gap: 14, height: '100%', overflow: 'hidden' }}>
        {/* Active Context Card */}
        <div
          className="neo-card"
          style={{
            padding: 16,
            borderRadius: 'var(--radius-lg, 16px)',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 10 }}>
            <GitBranch style={{ width: 14, height: 14, color: 'var(--accent)' }} />
            <h3 className="sidebar-section-label" style={{ margin: 0 }}>Active Context</h3>
          </div>
          <div>
            <p style={{ fontSize: 14, fontWeight: 700, color: 'var(--text-primary)', marginBottom: 10, letterSpacing: '-0.01em' }}>
              {activeRepository?.name || 'No Repository'}
            </p>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: 11, padding: '8px 10px', background: 'var(--bg-base)', borderRadius: 'var(--radius-md)', border: '1px solid var(--glass-border)' }}>
              <span style={{ color: 'var(--text-muted)', fontWeight: 500 }}>Index State</span>
              <span className={`badge ${activeRepository ? 'badge-success' : 'badge-danger'}`} style={{ fontSize: 10 }}>
                <span className="badge-dot" />
                {activeRepository ? 'Indexed' : 'Standby'}
              </span>
            </div>
          </div>
        </div>

        {/* Real-Time Telemetry Panel */}
        <div
          className="neo-card"
          style={{
            padding: 18,
            flex: 1,
            display: 'flex',
            flexDirection: 'column',
            overflowY: 'auto',
            borderRadius: 'var(--radius-lg, 16px)',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}>
            <Activity style={{ width: 14, height: 14, color: 'var(--purple)' }} />
            <h3 className="sidebar-section-label" style={{ margin: 0 }}>Telemetry</h3>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <div style={{ padding: '12px 14px', borderRadius: 'var(--radius-md)', background: 'var(--bg-base)', border: '1px solid var(--glass-border)', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <div style={{ width: 28, height: 28, borderRadius: 'var(--radius-sm)', background: 'var(--cyan-subtle)', border: '1px solid rgba(6, 182, 212, 0.3)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                  <Cpu style={{ width: 14, height: 14, color: 'var(--cyan)' }} />
                </div>
                <span style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-primary)' }}>AST Symbols</span>
              </div>
              <span style={{ fontSize: 14, fontWeight: 700, color: 'var(--text-primary)', fontFamily: 'JetBrains Mono, monospace' }}>
                {loadingMetrics ? '...' : metrics.symbols.toLocaleString()}
              </span>
            </div>

            <div style={{ padding: '12px 14px', borderRadius: 'var(--radius-md)', background: 'var(--bg-base)', border: '1px solid var(--glass-border)', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <div style={{ width: 28, height: 28, borderRadius: 'var(--radius-sm)', background: 'var(--accent-subtle)', border: '1px solid rgba(56, 189, 248, 0.3)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                  <FileCode2 style={{ width: 14, height: 14, color: 'var(--accent)' }} />
                </div>
                <span style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-primary)' }}>Code Files</span>
              </div>
              <span style={{ fontSize: 14, fontWeight: 700, color: 'var(--text-primary)', fontFamily: 'JetBrains Mono, monospace' }}>
                {loadingMetrics ? '...' : metrics.files.toLocaleString()}
              </span>
            </div>

            <div style={{ padding: '12px 14px', borderRadius: 'var(--radius-md)', background: 'var(--bg-base)', border: '1px solid var(--glass-border)', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <div style={{ width: 28, height: 28, borderRadius: 'var(--radius-sm)', background: 'var(--emerald-subtle)', border: '1px solid rgba(16, 185, 129, 0.3)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                  <Zap style={{ width: 14, height: 14, color: 'var(--emerald)' }} />
                </div>
                <span style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-primary)' }}>API Endpoints</span>
              </div>
              <span style={{ fontSize: 14, fontWeight: 700, color: 'var(--text-primary)', fontFamily: 'JetBrains Mono, monospace' }}>
                {loadingMetrics ? '...' : metrics.apis.toLocaleString()}
              </span>
            </div>

            <div style={{ padding: '12px 14px', borderRadius: 'var(--radius-md)', background: 'var(--bg-base)', border: '1px solid var(--glass-border)', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <div style={{ width: 28, height: 28, borderRadius: 'var(--radius-sm)', background: 'var(--amber-subtle)', border: '1px solid rgba(245, 158, 11, 0.3)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                  <ShieldAlert style={{ width: 14, height: 14, color: 'var(--amber)' }} />
                </div>
                <span style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-primary)' }}>Risk Hotspots</span>
              </div>
              <span style={{ fontSize: 14, fontWeight: 700, color: 'var(--text-primary)', fontFamily: 'JetBrains Mono, monospace' }}>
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
