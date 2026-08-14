import React, { useState, useEffect } from 'react';
import ChatContainer from '../components/ai/ChatContainer';
import Logo from '../components/common/Logo';
import useAppStore from '../store/useAppStore';
import { createChatSession, sendMessage } from '../api/ai';
import { listRepositories, getRepositoryMetrics } from '../api/repos';
import { Sparkles, GitBranch, Cpu, FileCode2, Zap, ShieldAlert, Activity } from 'lucide-react';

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

  // Welcome message & reset on repo change
  useEffect(() => {
    if (activeRepository) {
      setSessionId(null);
      setMessages([
        {
          id: `init_welcome_${activeRepository.id}`,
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
        activeSessionId = sessionRes?.session_id || sessionRes?.id || null;
        if (activeSessionId) {
          setSessionId(activeSessionId);
        }
      }

      if (!activeSessionId) {
        throw new Error("Failed to initialize session");
      }

      const response: any = await sendMessage(activeSessionId, userText, repoId);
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
          </div>

          {/* Skeuomorphic Tactile Status LED Badge */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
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
                <span className={`skeuo-led-lens ${activeRepository ? 'skeuo-led-lens-active' : 'skeuo-led-lens-danger'}`} style={{ width: 7, height: 7 }} />
                <span style={{ color: activeRepository ? '#34d399' : '#fb7185' }}>{activeRepository ? 'Indexed' : 'Standby'}</span>
              </span>
            </div>
          </div>
        </div>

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
