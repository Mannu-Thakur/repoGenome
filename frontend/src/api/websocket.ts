import useAppStore from '../store/useAppStore';

export function connectJobWebSocket(repoId?: string | null, onEvent?: (event: any) => void): () => void {
  let ws: WebSocket | null = null;
  let isClosed = false;
  let reconnectTimer: any = null;

  const connect = () => {
    if (isClosed) return;
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const isDev = window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1';
    const host = isDev ? `${window.location.hostname}:8000` : window.location.host;
    const wsUrl = repoId 
      ? `${protocol}//${host}/api/v1/ws/repositories/${repoId}`
      : `${protocol}//${host}/api/v1/ws/live`;
    
    try {
      ws = new WebSocket(wsUrl);

      ws.onopen = () => {
        useAppStore.getState().setWsConnected(true);
      };

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          if (onEvent) onEvent(data);

          // Auto-update job progress in global store if present
          if (data.type === 'job_progress' || data.status) {
            useAppStore.getState().setActiveJob({
              id: data.job_id || 'active',
              repo_id: repoId || 'global',
              status: data.status || 'indexing',
              progress: typeof data.progress === 'number' ? data.progress : 50,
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
          reconnectTimer = setTimeout(connect, 3000);
        }
      };
    } catch {
      useAppStore.getState().setWsConnected(false);
      if (!isClosed) {
        reconnectTimer = setTimeout(connect, 5000);
      }
    }
  };

  connect();

  return () => {
    isClosed = true;
    if (reconnectTimer) clearTimeout(reconnectTimer);
    if (ws) {
      ws.close();
    }
  };
}

