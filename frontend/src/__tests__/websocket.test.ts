import test from 'node:test';
import assert from 'node:assert/strict';

const storeMap = new Map<string, string>();
Object.defineProperty(globalThis, 'localStorage', {
  value: {
    getItem: (k: string) => storeMap.get(k) ?? null,
    setItem: (k: string, v: string) => { storeMap.set(k, String(v)); },
    removeItem: (k: string) => { storeMap.delete(k); },
    clear: () => { storeMap.clear(); },
  },
  configurable: true,
});

Object.defineProperty(globalThis, 'window', {
  value: {
    location: { protocol: 'http:', port: '5173', hostname: 'localhost', host: 'localhost:5173' },
  },
  configurable: true,
});

const createdSockets: MockWebSocket[] = [];

class MockWebSocket {
  url: string;
  onopen: (() => void) | null = null;
  onmessage: ((ev: { data: string }) => void) | null = null;
  onerror: (() => void) | null = null;
  onclose: ((ev: { code: number }) => void) | null = null;
  closed = false;

  constructor(url: string) {
    this.url = url;
    createdSockets.push(this);
  }

  close() {
    this.closed = true;
  }
}

Object.defineProperty(globalThis, 'WebSocket', { value: MockWebSocket, configurable: true });

const { connectJobWebSocket } = await import('../api/websocket');
const { default: useAppStore } = await import('../store/useAppStore');

test('connectJobWebSocket encodes token, updates activeJob on job_progress, and disconnects cleanly', () => {
  createdSockets.length = 0;
  storeMap.clear();
  useAppStore.getState().setToken('tok/with+special=');
  const events: any[] = [];

  const disconnect = connectJobWebSocket('repo-123', (ev) => events.push(ev));
  assert.equal(createdSockets.length, 1);
  const sock = createdSockets[0];
  assert.equal(
    sock.url,
    'ws://localhost:5173/api/v1/ws/repositories/repo-123?token=tok%2Fwith%2Bspecial%3D'
  );

  sock.onopen?.();
  assert.equal(useAppStore.getState().wsConnected, true);

  sock.onmessage?.({
    data: JSON.stringify({
      type: 'job_progress',
      job_id: 'job-9',
      repository_id: 'repo-123',
      status: 'PARSING',
      progress: 42,
      step: 'Parsing AST',
    }),
  });
  assert.equal(events.length, 1);
  assert.equal(useAppStore.getState().activeJob?.progress, 42);
  assert.equal(useAppStore.getState().activeJob?.current_step, 'Parsing AST');

  disconnect();
  assert.equal(sock.closed, true);
  assert.equal(sock.onmessage, null);
  assert.equal(sock.onopen, null);
  assert.equal(useAppStore.getState().wsConnected, false);
});

test('connectJobWebSocket does not schedule reconnect on 4001 auth rejection', async () => {
  createdSockets.length = 0;
  storeMap.clear();
  useAppStore.getState().syncSession();
  const disconnect = connectJobWebSocket(null);
  assert.equal(createdSockets.length, 1);
  assert.equal(createdSockets[0].url, 'ws://localhost:5173/api/v1/ws/live');
  createdSockets[0].onclose?.({ code: 4001 });
  assert.equal(useAppStore.getState().wsConnected, false);
  disconnect();
});
