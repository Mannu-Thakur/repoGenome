import useAppStore from '../store/useAppStore';

const BASE_URL = '/api/v1';

export async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = localStorage.getItem('token');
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
      try { 
        localStorage.removeItem('token');
        useAppStore.getState().setToken(null);
      } catch {}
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
