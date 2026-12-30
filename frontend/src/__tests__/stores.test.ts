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

const { default: useAppStore } = await import('../store/useAppStore');
const { default: useGraphStore } = await import('../store/useGraphStore');

test('useAppStore persists token/sidebar state and closes mobile sidebar on tab change', () => {
  storeMap.clear();
  useAppStore.getState().setToken('abc');
  assert.equal(storeMap.get('token'), 'abc');

  useAppStore.getState().setIsMobileSidebarOpen(true);
  useAppStore.getState().setActiveTab('graph-explorer');
  assert.equal(useAppStore.getState().activeTab, 'graph-explorer');
  assert.equal(useAppStore.getState().isMobileSidebarOpen, false);

  const prev = useAppStore.getState().isSidebarCollapsed;
  useAppStore.getState().toggleSidebarCollapsed();
  assert.equal(useAppStore.getState().isSidebarCollapsed, !prev);
  assert.equal(storeMap.get('repogenome_sidebar_collapsed'), String(!prev));

  useAppStore.getState().setSelectedGraphNodeId('node-xyz');
  assert.equal(useAppStore.getState().selectedGraphNodeId, 'node-xyz');
  useAppStore.getState().setSelectedGraphNodeId('');
  assert.equal(useAppStore.getState().selectedGraphNodeId, '');
});

test('useGraphStore clears stale nodes/edges and clones filter arrays immutably', () => {
  useGraphStore.getState().setNodesAndEdges(
    [{ id: '1', label: 'A', name: 'A', type: 'Function' } as any],
    [{ id: 'e1', source: '1', target: '1', type: 'CALLS' } as any]
  );
  assert.equal(useGraphStore.getState().nodes.length, 1);

  useGraphStore.getState().setNodesAndEdges([], []);
  assert.equal(useGraphStore.getState().nodes.length, 0);
  assert.equal(useGraphStore.getState().edges.length, 0);

  const labels = ['Class'] as any[];
  useGraphStore.getState().setFilters({ nodeLabels: labels });
  labels.push('Method');
  assert.deepEqual(useGraphStore.getState().filters.nodeLabels, ['Class']);
});

test('repository changes and sign-out clear stale workspace data', () => {
  const store = useAppStore.getState();
  store.setActiveRepository({ id: 'old', name: 'old' });
  store.setSelectedImpactTarget('old.py');
  store.setRiskCount(5);
  store.setActiveJob({ id: 'job', repo_id: 'old', status: 'parsing' });
  useGraphStore.getState().setSearchQuery('old');
  store.setRepositories([{ id: 'new', name: 'new' }]);
  const next = useAppStore.getState();
  assert.equal(next.activeRepository?.id, 'new');
  assert.equal(next.selectedImpactTarget, '');
  assert.equal(next.riskCount, 0);
  assert.equal(next.activeJob, null);
  assert.equal(useGraphStore.getState().searchQuery, '');
  store.setToken(null);
  assert.equal(useAppStore.getState().repositories.length, 0);
  assert.equal(useAppStore.getState().activeRepository, null);
});

test('another tab changing accounts clears local workspace without changing its credentials', () => {
  const store = useAppStore.getState();
  store.setToken('first');
  store.setActiveRepository({id: 'old', name: 'old'});
  store.setIsConnectModalOpen(true);
  const session = useAppStore.getState().sessionId;
  storeMap.set('token', 'second');
  storeMap.set('refresh_token', 'second-refresh');
  store.syncSession();
  store.syncSession();
  const current = useAppStore.getState();
  assert.equal(current.sessionId, session + 1);
  assert.equal(current.token, 'second');
  assert.equal(current.activeRepository, null);
  assert.equal(current.isConnectModalOpen, false);
  assert.equal(storeMap.get('refresh_token'), 'second-refresh');
  storeMap.clear();
  store.syncSession();
  assert.equal(useAppStore.getState().token, null);
});
