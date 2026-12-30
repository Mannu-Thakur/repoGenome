import useAppStore from '../store/useAppStore';

const BASE_URL = '/api/v1';
const AUTH_BYPASS_PATHS = ['/auth/login', '/auth/register', '/auth/refresh', '/auth/logout'];

let pending: { token: string; sessionId: number; promise: Promise<string | null> } | null = null;

function getToken(): string | null {
  return useAppStore.getState().token;
}

async function refresh(token: string, sessionId: number): Promise<string | null> {
  try {
    const refreshToken = localStorage.getItem('refresh_token');
    if (localStorage.getItem('token') !== token) {
      useAppStore.getState().syncSession();
      throw new Error('Session changed.');
    }
    if (!refreshToken) return null;
    const response = await fetch(`${BASE_URL}/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
    if (localStorage.getItem('token') !== token) {
      useAppStore.getState().syncSession();
      throw new Error('Session changed.');
    }
    if ([400, 401, 403, 422].includes(response.status)) return null;
    if (!response.ok) throw new Error('Session refresh unavailable. Please retry.');
    const data = await response.json();
    if (localStorage.getItem('token') !== token || localStorage.getItem('refresh_token') !== refreshToken) {
      useAppStore.getState().syncSession();
      throw new Error('Session changed.');
    }
    if (getToken() !== token || useAppStore.getState().sessionId !== sessionId) return null;
    if (!data?.access_token) throw new Error('Invalid refresh response.');
    if (data.refresh_token) localStorage.setItem('refresh_token', data.refresh_token);
    useAppStore.getState().setToken(data.access_token, true);
    return data.access_token;
  } catch {
    throw new Error('Session refresh unavailable. Please retry.');
  }
}

function tryRefreshAccessToken(token: string, sessionId: number) {
  if (pending?.token === token && pending.sessionId === sessionId) return pending.promise;
  // Refresh tokens are single-use across all tabs sharing this origin.
  async function rotate(): Promise<string | null> {
    const locks = globalThis.navigator?.locks;
    if (!locks) return refresh(token, sessionId);
    return await locks.request('repogenome-refresh', () => refresh(token, sessionId));
  }
  const promise = rotate().finally(() => {
    if (pending?.promise === promise) pending = null;
  });
  pending = { token, sessionId, promise };
  return promise;
}

export async function apiFetch<T>(path: string, options: RequestInit = {}, _retried = false): Promise<T> {
  const token = getToken();
  const sessionId = useAppStore.getState().sessionId;
  const headers = new Headers(options.headers);
  const method = (options.method || 'GET').toUpperCase();

  if (
    method !== 'GET' &&
    method !== 'HEAD' &&
    method !== 'DELETE' &&
    !(options.body instanceof FormData) &&
    !headers.has('Content-Type')
  ) {
    headers.set('Content-Type', 'application/json');
  }

  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  const response = await fetch(`${BASE_URL}${path}`, {
    ...options,
    headers
  });

  if (!response.ok) {
    if (response.status === 401) {
      const isAuthPath = AUTH_BYPASS_PATHS.some((p) => path.startsWith(p));
      if (token && !isAuthPath && useAppStore.getState().sessionId === sessionId) {
        // A slower 401 can arrive after another request already rotated this session.
        const current = getToken();
        const renewed = !_retried && (current === token
          ? await tryRefreshAccessToken(token, sessionId)
          : current);
        if (useAppStore.getState().sessionId !== sessionId) throw new Error('Session changed.');
        if (renewed && getToken() === renewed) return apiFetch<T>(path, options, true);
        // An old response must never sign out a newer session.
        if (getToken() === token) useAppStore.getState().setToken(null);
      }
    }
    let errorMsg = 'An error occurred';
    try {
      const data = await response.json();
      if (typeof data.detail === 'string') {
        errorMsg = data.detail;
      } else if (Array.isArray(data.detail)) {
        errorMsg = data.detail.map((err: any) => err.msg || JSON.stringify(err)).join('; ');
      } else if (data.detail && typeof data.detail === 'object') {
        errorMsg = JSON.stringify(data.detail);
      } else if (data.message) {
        errorMsg = data.message;
      }
    } catch {
      // ignore
    }
    throw new Error(errorMsg);
  }

  if (useAppStore.getState().sessionId !== sessionId) throw new Error('Session changed.');
  if (response.status === 204) {
    return (null as unknown) as T;
  }

  // Do not deliver a previous account's response to the new workspace.
  const text = await response.text();
  if (useAppStore.getState().sessionId !== sessionId) throw new Error('Session changed.');
  if (!text || !text.trim()) {
    return (null as unknown) as T;
  }

  try {
    return JSON.parse(text) as T;
  } catch {
    return (text as unknown) as T;
  }
}
