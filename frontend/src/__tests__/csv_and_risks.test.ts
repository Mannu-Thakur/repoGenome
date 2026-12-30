import test from 'node:test';
import assert from 'node:assert/strict';

import { escapeCsvCell } from '../utils/csv';
import { getRisks } from '../api/risks';
import { getGraphNodes } from '../api/graph';

test('escapeCsvCell neutralizes spreadsheet formula injection and preserves finite numbers', () => {
  assert.equal(escapeCsvCell('=CMD|"/C calc"!A0'), `"'=CMD|""/C calc""!A0"`);
  assert.equal(escapeCsvCell('+SUM(A1:A2)'), `"'+SUM(A1:A2)"`);
  assert.equal(escapeCsvCell('-2+3'), `"'-2+3"`);
  assert.equal(escapeCsvCell('@evil'), `"'@evil"`);
  assert.equal(escapeCsvCell('\tleading'), `"'\tleading"`);
  assert.equal(escapeCsvCell('  =1+1'), `"'  =1+1"`);
  assert.equal(escapeCsvCell(-42), `"-42"`);
  assert.equal(escapeCsvCell('line1\nline2'), `"line1 line2"`);
  assert.equal(escapeCsvCell('safe "value"'), `"safe ""value"""`);
});

test('getRisks and getGraphNodes build clean query strings', async () => {
  const seenUrls: string[] = [];
  const origFetch = globalThis.fetch;
  globalThis.fetch = (async (input: RequestInfo | URL) => {
    seenUrls.push(String(input));
    return new Response(JSON.stringify([]), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    });
  }) as typeof fetch;

  try {
    await getRisks('repo-1', { severity: 'ALL', finding_type: 'god_class', limit: 50, offset: 100 });
    await getGraphNodes('repo-1', { limit: 1000, offset: 500 });
    await getGraphNodes('repo-1', { offset: 1, versionId: 'v1', focusId: 'n2', includePrevious: true });
  } finally {
    globalThis.fetch = origFetch;
  }

  assert.equal(seenUrls.length, 3);
  assert.ok(seenUrls[2].endsWith('?offset=1&include_previous=true&version_id=v1&focus_id=n2'));
  assert.match(seenUrls[0], /\/repositories\/repo-1\/risks\?finding_type=god_class&limit=50&offset=100$/);
  assert.doesNotMatch(seenUrls[0], /severity=ALL/);
  assert.match(seenUrls[1], /\/repositories\/repo-1\/graph\/nodes\?limit=1000&offset=500$/);
});
