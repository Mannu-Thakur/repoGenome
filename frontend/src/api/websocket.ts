import useAppStore from '../store/useAppStore';

const safeGetToken = (): string | null => {
  try {
    return localStorage.getItem('token') || useAppStore.getState().token;
  } catch {
    return useAppStore.getState().token;
  }
};

export function connectJobWebSocket(repoId?: string | null, onEvent?: (event: any) => void): () => void {
  let ws: WebSocket | null = null;
  let isClosed = false;
  let reconnectTimer: ReturnType<typeof setTimeout> | null = null;

  const connect = () => {
    if (isClosed) return;
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const envWsUrl = (import.meta as any).env?.VITE_WS_URL?.replace(/\/+$/, '');
    const token = safeGetToken();
    const tokenParam = token ? `?token=${encodeURIComponent(token)}` : '';
    const path = repoId
      ? `/api/v1/ws/repositories/${encodeURIComponent(repoId)}`
      : '/api/v1/ws/live';
    let wsUrl = '';
    if (envWsUrl) {
      wsUrl = `${envWsUrl}${path}${tokenParam}`;
    } else {
      const isDevPort = ['5173', '5174', '3000', '4173'].includes(window.location.port);
      const host = isDevPort ? `${window.location.hostname}:8000` : window.location.host;
      wsUrl = `${protocol}//${host}${path}${tokenParam}`;
    }
    
    try {
      ws = new WebSocket(wsUrl);

      ws.onopen = () => {
        useAppStore.getState().setWsConnected(true);
      };

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          if (onEvent) onEvent(data);

          // Auto-update job progress in global store only when an explicit job progress event fires
          if (data.type === 'job_progress' && typeof data.progress === 'number') {
            useAppStore.getState().setActiveJob({
              id: data.job_id || 'active',
              repo_id: data.repository_id || repoId || 'global',
              status: data.status || 'INDEXING',
              progress: data.progress,
              current_step: data.step || data.message || 'Processing AST'
            });
          }
        } catch (e) {
          console.error('Failed to parse WebSocket message:', e);
        }
      };

      ws.onerror = () => {
        useAppStore.getState().setWsConnected(false);
      };

      ws.onclose = (event) => {
        useAppStore.getState().setWsConnected(false);
        // Do not endlessly retry when the server explicitly rejects authentication
        if (!isClosed && event.code !== 4001) {
          if (reconnectTimer) clearTimeout(reconnectTimer);
          reconnectTimer = setTimeout(connect, 3000);
        }
      };
    } catch {
      useAppStore.getState().setWsConnected(false);
      if (!isClosed) {
        if (reconnectTimer) clearTimeout(reconnectTimer);
        reconnectTimer = setTimeout(connect, 5000);
      }
    }
  };

  connect();

  return () => {
    isClosed = true;
    if (reconnectTimer) {
      clearTimeout(reconnectTimer);
      reconnectTimer = null;
    }
    if (ws) {
      ws.onclose = null;
      ws.onerror = null;
      ws.close();
      ws = null;
    }
    useAppStore.getState().setWsConnected(false);
  };
}

