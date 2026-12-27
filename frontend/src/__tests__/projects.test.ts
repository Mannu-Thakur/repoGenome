import test from 'node:test';
import assert from 'node:assert/strict';

import { listOrgProjects, createOrgProject, deleteOrgProject } from '../api/auth';
import { uploadRepositoryArchive } from '../api/repos';

test('projects API helpers call expected endpoints and methods', async () => {
  const calls: Array<{ url: string; method: string; body?: any }> = [];
  const origFetch = globalThis.fetch;
  globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
    calls.push({ url: String(input), method: init?.method || 'GET', body: init?.body });
    return new Response(JSON.stringify({ id: 'p1', organization_id: 'o1', name: 'Core' }), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    });
  }) as typeof fetch;

  try {
    await listOrgProjects('o1');
    await createOrgProject('o1', { name: 'Core' });
    await deleteOrgProject('o1', 'p1');
    await deleteOrgProject('o/1', 'p/2');
    const fakeFile = new File(['abc'], 'repo.zip', { type: 'application/zip' });
    await uploadRepositoryArchive(fakeFile, 'repo', 'main', 'p1');
  } finally {
    globalThis.fetch = origFetch;
  }

  assert.match(calls[0].url, /\/organizations\/o1\/projects$/);
  assert.equal(calls[0].method, 'GET');
  assert.match(calls[1].url, /\/organizations\/o1\/projects$/);
  assert.equal(calls[1].method, 'POST');
  assert.match(calls[2].url, /\/organizations\/o1\/projects\/p1$/);
  assert.equal(calls[2].method, 'DELETE');
  assert.match(calls[3].url, /\/organizations\/o%2F1\/projects\/p%2F2$/);
  assert.match(calls[4].url, /\/repositories\/upload$/);
  assert.equal(calls[4].method, 'POST');
  assert.ok(calls[4].body instanceof FormData);
  assert.equal((calls[4].body as FormData).get('project_id'), 'p1');
});
