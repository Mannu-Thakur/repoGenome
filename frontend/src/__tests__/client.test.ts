import test from 'node:test';
import assert from 'node:assert/strict';

function createMemoryStorage() {
  const store = new Map<string, string>();
  return {
    getItem: (k: string) => store.get(k) ?? null,
    setItem: (k: string, v: string) => { store.set(k, String(v)); },
    removeItem: (k: string) => { store.delete(k); },
    clear: () => { store.clear(); },
  };
}

const memoryStorage = createMemoryStorage();
Object.defineProperty(globalThis, 'localStorage', { value: memoryStorage, configurable: true });

const { apiFetch } = await import('../api/client');
const { default: useAppStore } = await import('../store/useAppStore');

test('apiFetch performs single-flight token refresh on concurrent 401 responses', async () => {
  memoryStorage.clear();
  memoryStorage.setItem('token', 'expired-token');
  memoryStorage.setItem('refresh_token', 'valid-refresh');
  useAppStore.getState().setToken('expired-token');

  let refreshCalls = 0;
  globalThis.fetch = (async (input: string | URL, init?: RequestInit) => {
    const url = String(input);
    const auth = new Headers(init?.headers).get('Authorization');
    if (url === '/api/v1/auth/refresh') {
      refreshCalls += 1;
      await new Promise((r) => setTimeout(r, 15));
      return new Response(
        JSON.stringify({ access_token: 'fresh-access', refresh_token: 'fresh-refresh' }),
        { status: 200, headers: { 'Content-Type': 'application/json' } }
      );
    }
    if (auth === 'Bearer fresh-access') {
      return new Response(JSON.stringify({ ok: true, path: url }), { status: 200 });
    }
    return new Response(JSON.stringify({ detail: 'Expired' }), { status: 401 });
  }) as typeof fetch;

  const [r1, r2] = await Promise.all([
    apiFetch<{ ok: boolean }>('/repositories'),
    apiFetch<{ ok: boolean }>('/users/me'),
  ]);

  assert.equal(refreshCalls, 1);
  assert.equal(r1.ok, true);
  assert.equal(r2.ok, true);
  assert.equal(memoryStorage.getItem('token'), 'fresh-access');
  assert.equal(memoryStorage.getItem('refresh_token'), 'fresh-refresh');
  assert.equal(useAppStore.getState().token, 'fresh-access');
});

test('apiFetch clears both tokens when refresh fails', async () => {
  memoryStorage.clear();
  memoryStorage.setItem('token', 'expired');
  memoryStorage.setItem('refresh_token', 'revoked');
  useAppStore.getState().setToken('expired');

  globalThis.fetch = (async (input: string | URL) => {
    const url = String(input);
    return new Response(JSON.stringify({ detail: 'Unauthorized' }), {
      status: url.endsWith('/auth/refresh') ? 401 : 401,
    });
  }) as typeof fetch;

  await assert.rejects(() => apiFetch('/repositories'), /Unauthorized/);
  assert.equal(memoryStorage.getItem('token'), null);
  assert.equal(memoryStorage.getItem('refresh_token'), null);
  assert.equal(useAppStore.getState().token, null);
});

test('apiFetch bypasses refresh on auth endpoints and formats validation errors', async () => {
  memoryStorage.clear();
  memoryStorage.setItem('refresh_token', 'should-not-use');
  let calls = 0;
  globalThis.fetch = (async () => {
    calls += 1;
    return new Response(
      JSON.stringify({ detail: [{ msg: 'Invalid email' }, { msg: 'Password too short' }] }),
      { status: 422 }
    );
  }) as typeof fetch;

  await assert.rejects(
    () => apiFetch('/auth/register', { method: 'POST', body: JSON.stringify({}) }),
    /Invalid email; Password too short/
  );
  assert.equal(calls, 1);
});

test('apiFetch handles 204 empty responses cleanly and leaves FormData headers untouched', async () => {
  memoryStorage.clear();
  let capturedContentType: string | null = 'unset';
  globalThis.fetch = (async (_input: string | URL, init?: RequestInit) => {
    capturedContentType = new Headers(init?.headers).get('Content-Type');
    return new Response(null, { status: 204 });
  }) as typeof fetch;

  const form = new FormData();
  form.append('name', 'repo');
  const res = await apiFetch('/repositories/upload', { method: 'POST', body: form });
  assert.equal(res, null);
  assert.equal(capturedContentType, null);
});
