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

test('a delayed refresh cannot restore a signed-out session', async () => {
  const store = useAppStore.getState();
  store.setToken('old');
  memoryStorage.setItem('refresh_token', 'old-refresh');
  globalThis.fetch = async (input) => {
    if (String(input).endsWith('/auth/refresh')) {
      store.setToken(null);
      return new Response(JSON.stringify({ access_token: 'late' }));
    }
    return new Response('{}', { status: 401 });
  };
  await assert.rejects(apiFetch('/repositories'));
  assert.equal(memoryStorage.getItem('token'), null);
  assert.equal(useAppStore.getState().token, null);
});

test('missing refresh credentials do not block a later refresh', async () => {
  const store = useAppStore.getState();
  store.setToken('expired');
  globalThis.fetch = async () => new Response('{}', { status: 401 });
  await assert.rejects(apiFetch('/repositories'));
  store.setToken('next');
  memoryStorage.setItem('refresh_token', 'next-refresh');
  globalThis.fetch = async (input, init) => {
    if (String(input).endsWith('/auth/refresh')) {
      return new Response(JSON.stringify({ access_token: 'renewed' }));
    }
    return new Response('{}', { status: new Headers(init?.headers).get('Authorization') === 'Bearer renewed' ? 200 : 401 });
  };
  await apiFetch('/repositories');
  assert.equal(useAppStore.getState().token, 'renewed');
});

test('late 401 retries once with the rotated token for the same session', async () => {
  const store = useAppStore.getState();
  store.setToken('old');
  let calls = 0;
  globalThis.fetch = async (_url, init) => {
    if (++calls === 1) {
      store.setToken('new', true);
      return new Response('{}', { status: 401 });
    }
    assert.equal(new Headers(init?.headers).get('Authorization'), 'Bearer new');
    return new Response('{"ok":true}');
  };
  assert.deepEqual(await apiFetch('/repositories'), { ok: true });
  assert.equal(calls, 2);
});

test('an account change discards late results and never replays a previous request', async () => {
  const store = useAppStore.getState();
  for (const status of [200, 204, 401]) {
    store.setToken('old');
    let calls = 0;
    globalThis.fetch = async () => {
      calls++;
      store.setToken('new');
      return new Response(status === 204 ? null : '{}', { status });
    };
    await assert.rejects(apiFetch('/repositories'));
    assert.equal(calls, 1);
    assert.equal(useAppStore.getState().token, 'new');
  }
});

test('temporary refresh failure preserves credentials for retry', async () => {
  useAppStore.getState().setToken('old');
  memoryStorage.setItem('refresh_token', 'retry');
  globalThis.fetch = async url => new Response('{}', {
    status: String(url).endsWith('/auth/refresh') ? 503 : 401
  });
  await assert.rejects(apiFetch('/repositories'), /refresh unavailable/);
  assert.equal(memoryStorage.getItem('refresh_token'), 'retry');
  assert.equal(useAppStore.getState().token, 'old');
});

test('waiting for another tab to rotate cannot revoke the new credentials', async () => {
  const previous = Object.getOwnPropertyDescriptor(globalThis, 'navigator');
  useAppStore.getState().setToken('before');
  memoryStorage.setItem('refresh_token', 'before-refresh');
  let calls = 0;
  try {
    Object.defineProperty(globalThis, 'navigator', {
      value: { locks: { request: async (key: string, callback: () => Promise<unknown>) => {
        assert.equal(key, 'repogenome-refresh');
        memoryStorage.setItem('token', 'other-tab');
        memoryStorage.setItem('refresh_token', 'other-refresh');
        return callback();
      } } }, configurable: true,
    });
    globalThis.fetch = async () => {
      calls++;
      return new Response('{}', { status: 401 });
    };
    await assert.rejects(apiFetch('/repositories'));
    assert.equal(calls, 1);
    assert.equal(useAppStore.getState().token, 'other-tab');
    assert.equal(memoryStorage.getItem('refresh_token'), 'other-refresh');
  } finally {
    if (previous) Object.defineProperty(globalThis, 'navigator', previous);
    else Reflect.deleteProperty(globalThis, 'navigator');
  }
});
