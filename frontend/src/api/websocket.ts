import useAppStore from '../store/useAppStore';

export function connectJobWebSocket(repoId?: string | null, onEvent?: (event: any) => void): () => void {
  let ws: WebSocket | null = null;
  let isClosed = false;
  let reconnectTimer: any = null;

  const connect = () => {
    if (isClosed) return;
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const envWsUrl = (import.meta as any).env?.VITE_WS_URL;
    let wsUrl = '';
    if (envWsUrl) {
      wsUrl = repoId ? `${envWsUrl}/api/v1/ws/repositories/${repoId}` : `${envWsUrl}/api/v1/ws/live`;
    } else {
      const isDevPort = ['5173', '5174', '3000', '4173'].includes(window.location.port);
      const host = isDevPort ? `${window.location.hostname}:8000` : window.location.host;
      wsUrl = repoId 
        ? `${protocol}//${host}/api/v1/ws/repositories/${repoId}`
        : `${protocol}//${host}/api/v1/ws/live`;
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
              repo_id: repoId || 'global',
              status: data.status || 'INDEXING',
              progress: data.progress,
              current_step: data.step || 'Processing AST'
            });
          }
        } catch (e) {
          console.error('Failed to parse WebSocket message:', e);
        }
      };

      ws.onerror = () => {
        useAppStore.getState().setWsConnected(false);
      };

      ws.onclose = () => {
        useAppStore.getState().setWsConnected(false);
        if (!isClosed) {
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
  };
}

