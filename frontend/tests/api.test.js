import test from 'node:test';
import assert from 'node:assert/strict';
import { ApiError, checkReadiness, externalUrl, sendChat, validChatResult } from '../src/api.js';

test('source URL policy permits only ordinary HTTP(S) links', () => {
  assert.equal(externalUrl('https://example.org/page'), 'https://example.org/page');
  for (const url of ['javascript:alert(1)', 'data:text/html,hi', '/relative', 'https://user:password@example.org', 'file:///etc/passwd']) {
    assert.equal(externalUrl(url), '');
  }
});

test('readiness calls the same-origin Java API and handles 503 readiness', async t => {
  t.mock.method(globalThis, 'fetch', async (path, options) => {
    assert.equal(path, '/api/ready');
    assert.equal(options.cache, 'no-store');
    return Response.json({ status: 'NOT_READY', indexedChunks: 5, missingCuratedRecords: 3, reason: 'INDEX_INCOMPLETE' }, { status: 503 });
  });
  assert.equal((await checkReadiness()).missingCuratedRecords, 3);
});

test('chat uses relative API, forwards JSON and recognizes insufficient evidence', async t => {
  const body = { question: 'Unknown topic', language: 'auto', topK: 5 };
  t.mock.method(globalThis, 'fetch', async (path, options) => {
    assert.equal(path, '/api/chat');
    assert.equal(options.method, 'POST');
    assert.deepEqual(JSON.parse(options.body), body);
    return Response.json({ requestId: 'r', status: 'insufficient_evidence', answer: 'No evidence', answerLanguage: 'english',
      retrievalQuery: body.question, retrievedCount: 3, sources: [], mapMarkers: [] });
  });
  assert.equal((await sendChat(body)).status, 'insufficient_evidence');
});

test('chat rejects malformed citation identity and does not expose malicious provider details', async t => {
  const response = { requestId: 'uuid', status: 'success', answer: '[SOURCE 1]', answerLanguage: 'english',
    retrievalQuery: 'test', retrievedCount: 1, sources: [{ sourceNumber: 4, title: 'Test', excerpt: 'Text' }], mapMarkers: [] };
  assert.equal(validChatResult(response), false);
  const stub = t.mock.method(globalThis, 'fetch', async () => Response.json(response));
  await assert.rejects(sendChat({}), error => error instanceof ApiError && error.code === 'INVALID_RESPONSE');
  stub.mock.mockImplementation(async () => Response.json({ code: 'RAG_UNAVAILABLE', message: 'private provider payload' },
    { status: 503, headers: { 'X-Request-ID': 'request-id' } }));
  await assert.rejects(sendChat({}), error => error.code === 'RAG_UNAVAILABLE' &&
    error.requestId === 'request-id' && !error.message.includes('private provider payload'));
});
