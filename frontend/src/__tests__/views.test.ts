import assert from 'node:assert/strict';
import test from 'node:test';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server.browser';
import Repositories, { mapRepoToDisplay } from '../views/RepositoriesView';
import { matchesNode } from '../components/graph/ArchitectureGraph';
import Graph from '../views/GraphExplorerView';
import Risk from '../views/RiskAnalysisView';
import Impact from '../views/ImpactAnalysisView';
import ChatContainer from '../components/ai/ChatContainer';
import Assistant from '../views/AiAssistantView';
import Matrix from '../views/ApiMatrixView';
import Code from '../views/CodeIntelView';
import Settings from '../views/SettingsView';
import Connect from '../components/ingestion/ConnectRepoModal';
import { isJobActive } from '../api/indexes';
import { normalizeCitations } from '../api/ai';
import { MarkdownRenderer } from '../components/common/MarkdownRenderer';

for (const [name, view] of Object.entries({ Repositories, Graph, Risk, Impact, Assistant, Matrix, Code, Settings })) {
  test(name + ' renders before a repository is selected', () => {
    const html = renderToStaticMarkup(createElement(view));
    assert.ok(html.length > 0);
    assert.doesNotMatch(html, /NaN|undefined%/);
    if (name === 'Graph') assert.match(html, /Select or connect a repository/);
  });
}

test('history loading prevents sending prompts and respects backend message length', () => {
  const html = renderToStaticMarkup(createElement(ChatContainer, { loadingHistory: true }));
  assert.match(html, /<input[^>]*disabled/);
  assert.match(html, /maxLength="4000"/i);
  assert.match(html, /aria-label="Send message"[^>]*disabled/);
  assert.doesNotMatch(html, /<button[^>]*type="button"/);
});

test('connection form defaults to the repository default branch', () => {
  const html = renderToStaticMarkup(createElement(Connect, { isOpen: true }));
  assert.match(html, /Use repository default/);
  assert.match(html, /Local repositories without a project are shared/);
  assert.match(html, /type="url"[^>]*maxlength="1024"/i);
  assert.doesNotMatch(html, /value="main"/);
});

test('graph filters use indexed roles and combine type with search', () => {
  const handler = { name: 'orders', label: 'orders', type: 'Method', id: '1', isApiHandler: true };
  assert.equal(matchesNode(handler, 'api', 'ord'), true);
  assert.equal(matchesNode(handler, 'api', 'other'), false);
  assert.equal(matchesNode(handler, 'function', ''), true);
  assert.equal(matchesNode(handler, 'database', ''), false);
  assert.equal(matchesNode({ ...handler, isDatabaseEntity: true }, 'database', ''), true);
});

test('job activity covers every backend stage and stops on terminal states', () => {
  for (const stage of ['queued', 'CLONING', 'parsing', 'analyzing', 'building_graph', 'analyzing_risks', 'building_index']) {
    assert.ok(isJobActive(stage));
  }
  for (const stage of ['cancelled', 'failed', 'COMPLETED']) assert.equal(isJobActive(stage), false);
});

test('impact controls match API bounds and avoid fabricated quick samples', () => {
  const html = renderToStaticMarkup(createElement(Impact));
  assert.match(html, /id="depth-slider"[^>]*max="6"/);
  assert.match(html, /id="target-symbol"[^>]*maxlength="500"/i);
  assert.doesNotMatch(html, /DatabasePool/);
});

test('repository status and indexing date use the published snapshot even without symbols', () => {
  const created_at = '2023-01-01T00:00:00Z';
  const last_indexed_at = '2026-12-12T12:00:00Z';
  const pending = mapRepoToDisplay({ created_at, stats: { files: 0, symbols: 0 } });
  assert.equal(pending.status, 'Connected');
  assert.notEqual(pending.date, new Date(created_at).toLocaleDateString());
  const ready = mapRepoToDisplay({ created_at, stats: { files: 0, symbols: 0, last_indexed_at } });
  assert.equal(ready.status, 'Indexed');
  assert.equal(ready.date, new Date(last_indexed_at).toLocaleDateString());
});


test('assistant renders flat and nested API citations with source locations and paths', () => {
  const citations = normalizeCitations([
    { id: 'direct', sourcePath: 'src/index.ts' },
    { claim: '[api/auth.py:7]', evidence: [
      { file_path: 'api/auth.py', line_start: 7, line_end: 12, content_snippet: 'def login():',
        graph_path: { nodes: ['login', 'verify'], relationships: ['CALLS'] } },
      { file_path: 'api/token.py', line_start: 6 },
    ] },
  ]);
  assert.equal(new Set(citations.map(c => c.id)).size, 3);
  assert.equal(citations[1].sourcePath, 'api/auth.py');
  assert.equal(citations[1].content, 'def login():');
  assert.deepEqual(citations[1].graphPath?.edges, ['CALLS']);
  const html = renderToStaticMarkup(createElement(ChatContainer, {
    messages: [{ role: 'assistant', content: 'Sources', id: 'answer', citations }],
  }));
  assert.match(html, /auth\.py:7/);
  assert.match(html, /token\.py:6/);
  assert.match(html, /index\.ts/);
});

test('assistant markdown preserves identifiers and rejects malformed links', () => {
  const html = renderToStaticMarkup(createElement(MarkdownRenderer, {
    content: 'check_user_role _active_ [external](/\\example.org) [ok](/docs)',
  }));
  assert.match(html, /check_user_role/);
  assert.match(html, /<em[^>]*>active<\/em>/);
  assert.doesNotMatch(html, /example\.org/);
  assert.match(html, /href="\/docs"/);
});
