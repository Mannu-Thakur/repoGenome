import useAppStore from '../store/useAppStore';

const BASE_URL = '/api/v1';
const AUTH_BYPASS_PATHS = ['/auth/login', '/auth/register', '/auth/refresh', '/auth/logout'];

let refreshPromise: Promise<string | null> | null = null;

function clearSessionTokens(): void {
  try {
    localStorage.removeItem('token');
    localStorage.removeItem('refresh_token');
  } catch {
    // ignore storage errors
  }
  try {
    useAppStore.getState().setToken(null);
  } catch {
    // ignore store errors
  }
}

async function tryRefreshAccessToken(): Promise<string | null> {
  if (refreshPromise) return refreshPromise;
  refreshPromise = (async () => {
    let refreshToken: string | null = null;
    try {
      refreshToken = localStorage.getItem('refresh_token');
    } catch {
      return null;
    }
    if (!refreshToken) return null;
    try {
      const resp = await fetch(`${BASE_URL}/auth/refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
      if (!resp.ok) {
        return null;
      }
      const data = await resp.json();
      if (!data?.access_token) return null;
      try {
        localStorage.setItem('token', data.access_token);
        if (data.refresh_token) {
          localStorage.setItem('refresh_token', data.refresh_token);
        }
      } catch {
        // ignore storage errors
      }
      try {
        useAppStore.getState().setToken(data.access_token);
      } catch {
        // ignore store errors
      }
      return data.access_token as string;
    } catch {
      return null;
    } finally {
      refreshPromise = null;
    }
  })();
  return refreshPromise;
}

export async function apiFetch<T>(path: string, options: RequestInit = {}, _retried = false): Promise<T> {
  let token: string | null = null;
  try {
    token = localStorage.getItem('token');
  } catch {
    token = null;
  }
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
      if (!_retried && !isAuthPath) {
        const refreshedToken = await tryRefreshAccessToken();
        if (refreshedToken) {
          return apiFetch<T>(path, options, true);
        }
      }
      clearSessionTokens();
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

  if (response.status === 204) {
    return (null as unknown) as T;
  }

  // Handle empty responses safely
  const text = await response.text();
  if (!text || !text.trim()) {
    return (null as unknown) as T;
  }

  try {
    return JSON.parse(text) as T;
  } catch {
    return (text as unknown) as T;
  }
}
