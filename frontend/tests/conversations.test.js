import test from 'node:test';
import assert from 'node:assert/strict';
import {
  accountStorageKey, addThread, appendTurn, chatPayload, citationNumbers, createThread, DEFAULT_OPTIONS,
  deleteThread, emptyState, loadConversations, MAX_THREADS, MAX_TURNS,
  outgoingHistory, saveConversations, STORAGE_KEY,
} from '../src/conversations.js';

function result(overrides = {}) {
  return {
    requestId: 'request-1', answer: 'Grounded [SOURCE 2].', status: 'success',
    retrievalQuery: 'Eastern Chalukyas', answerLanguage: 'english', retrievedCount: 2,
    sources: [{ sourceNumber: 1, title: 'Uncited record', excerpt: 'Evidence' },
      { sourceNumber: 2, title: 'Cited record', excerpt: 'Evidence' }],
    mapMarkers: [], ...overrides,
  };
}

function turn(i, overrides = {}) {
  return { id: 'turn-' + i, question: 'Question ' + i, result: result(overrides) };
}
const storage = () => {
  const items = new Map();
  return { getItem: key => items.get(key) ?? null, setItem: (key, val) => items.set(key, val) };
};

test('recognizes bracket, Unicode whitespace, combined and Markdown citations, not dates', () => {
  assert.deepEqual([...citationNumbers('624 CE [SOURCE 1] Source 2, 3 and Source 4; **Source:** #5.')], [1,2,3,4,5]);
});

test('history uses three successful queries and only cited titles; never previous answers', () => {
  const turns = [turn(0), turn(1), turn(2, {
    status: 'insufficient_evidence', answer: 'No evidence', sources: [],
  }), turn(3), turn(4, { retrievalQuery: 'x'.repeat(700) })];
  const history = outgoingHistory(turns);
  assert.equal(history.length, 3);
  assert.deepEqual(history[0], { query: 'Eastern Chalukyas', citedTitles: ['Cited record'] });
  assert.equal(history[2].query.length, 500);
  assert.ok(history.every(item => !Object.hasOwn(item, 'answer') && !Object.hasOwn(item, 'sources')));
});

test('payload includes actual API contract and trims filters', () => {
  assert.deepEqual(chatPayload('  ప్రశ్న  ', { ...DEFAULT_OPTIONS, language: 'telugu', district: ' Guntur ', category: ' History ', topK: 3, itinerary: true }, [turn(0)]), {
    question: 'ప్రశ్న', language: 'telugu', topK: 3, filters: { district: 'Guntur', category: 'History' },
    history: [{ query: 'Eastern Chalukyas', citedTitles: ['Cited record'] }], itinerary: true,
  });
});

test('keeps bounded conversations and turns, preserves active selection', () => {
  let state = emptyState();
  for (let i = 0; i < MAX_THREADS + 2; i++) state = addThread(state, createThread('thread-' + i));
  assert.equal(state.threads.length, MAX_THREADS);
  const id = state.activeId;
  for (let i = 0; i < MAX_TURNS + 2; i++) state = appendTurn(state, id, turn(i));
  assert.equal(state.threads[0].turns.length, MAX_TURNS);
  assert.equal(state.threads[0].title, 'Question 0');
  assert.equal(state.threads[0].turns[0].id, 'turn-2');
  state = deleteThread(state, id);
  assert.equal(state.threads.length, MAX_THREADS - 1);
  assert.equal(state.activeId, state.threads[0].id);
});

test('storage round-trip and corrupted data recovery', () => {
  const store = storage();
  let state = emptyState();
  state = appendTurn(state, state.activeId, turn(2));
  assert.equal(saveConversations(state, store), true);
  assert.deepEqual(loadConversations(store), state);
  store.setItem(STORAGE_KEY, 'malformed');
  assert.equal(loadConversations(store).threads[0].turns.length, 0);
  store.setItem(STORAGE_KEY, JSON.stringify({ activeId: 'x', threads: [{ id: 'x', title: 'Bad', turns: [{ id: 'a', question: 'Q', result: {} }] }] }));
  assert.equal(loadConversations(store).threads[0].turns.length, 0);
  assert.equal(saveConversations(state, { setItem() { throw new Error('quota'); } }), false);
});

test('account storage keys isolate histories without migrating anonymous conversations', () => {
  const store = storage();
  let state = emptyState();
  state = appendTurn(state, state.activeId, turn(1));
  const alice = accountStorageKey('alice');
  const bob = accountStorageKey('bob');
  saveConversations(state, store, alice);
  assert.deepEqual(loadConversations(store, alice), state);
  assert.equal(loadConversations(store, bob).threads[0].turns.length, 0);
  assert.equal(loadConversations(store).threads[0].turns.length, 0);
});
