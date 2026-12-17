import { validChatResult } from './api.js';

export const STORAGE_KEY = 'heritagegpt.conversations.v1';
export const accountStorageKey = userId => STORAGE_KEY + '.account.' + userId;
export const MAX_THREADS = 12;
export const MAX_TURNS = 30;
export const DEFAULT_OPTIONS = { language: 'auto', district: '', category: '', topK: 5, itinerary: false };

export function createThread(id = crypto.randomUUID()) {
  return { id, title: 'New conversation', turns: [] };
}

export function emptyState() {
  const thread = createThread();
  return { activeId: thread.id, threads: [thread] };
}

// Ignore corrupted or older local storage without breaking startup.
export function loadConversations(storage, key = STORAGE_KEY) {
  try {
    const data = JSON.parse((storage ?? globalThis.localStorage).getItem(key));
    if (!data || !Array.isArray(data.threads)) return emptyState();
    const seen = new Set();
    const threads = data.threads.filter(thread =>
      thread && typeof thread.id === 'string' && /^[a-zA-Z0-9-]{1,80}$/.test(thread.id) &&
      !seen.has(thread.id) && seen.add(thread.id) && typeof thread.title === 'string' && Array.isArray(thread.turns)
    ).slice(0, MAX_THREADS).map(thread => ({
      id: thread.id, title: thread.title.slice(0, 80) || 'New conversation',
      turns: thread.turns.filter(turn => turn && typeof turn.id === 'string' &&
        /^[a-zA-Z0-9-]{1,80}$/.test(turn.id) && typeof turn.question === 'string' &&
        turn.question.length <= 2000 && validChatResult(turn.result)).slice(-MAX_TURNS),
    }));
    if (!threads.length) return emptyState();
    return { activeId: threads.some(t => t.id === data.activeId) ? data.activeId : threads[0].id, threads };
  } catch { return emptyState(); }
}

export function saveConversations(state, storage, key = STORAGE_KEY) {
  try { (storage ?? globalThis.localStorage).setItem(key, JSON.stringify(state)); return true; }
  catch { return false; }
}

export function addThread(state, thread = createThread()) {
  return { activeId: thread.id, threads: [thread, ...state.threads].slice(0, MAX_THREADS) };
}

export function deleteThread(state, id) {
  const threads = state.threads.filter(t => t.id !== id);
  if (!threads.length) return emptyState();
  return { threads, activeId: state.activeId === id ? threads[0].id : state.activeId };
}

export function appendTurn(state, id, turn) {
  return { ...state, threads: state.threads.map(thread => thread.id !== id ? thread : {
    ...thread, title: thread.turns.length ? thread.title : turn.question.slice(0, 80),
    turns: [...thread.turns, turn].slice(-MAX_TURNS),
  }) };
}

// Align with Python's numbered-citation parser, including Unicode spaces.
const SOURCE_PATTERN = /\bsources?(?:\s|\*|_|:|#)+(\d+(?:\s*(?:[,;&/–—-]|\band\b)\s*(?:sources?\s+)?\d+)*)\b/gi;
export function citationNumbers(answer = '') {
  const numbers = new Set();
  for (const match of answer.matchAll(SOURCE_PATTERN)) {
    for (const number of match[1].matchAll(/\d+/g)) numbers.add(Number(number[0]));
  }
  return numbers;
}

export function outgoingHistory(turns) {
  return turns.filter(t => t.result.status === 'success' && t.result.retrievalQuery.trim())
    .slice(-3).map(({ result }) => {
      const cited = citationNumbers(result.answer);
      return {
        query: result.retrievalQuery.trim().slice(0, 500),
        citedTitles: [...new Set(result.sources.filter(source => cited.has(source.sourceNumber))
          .map(source => source.title.trim().slice(0, 100)).filter(Boolean))].slice(0, 5),
      };
    });
}

export function chatPayload(question, options, turns) {
  return {
    question: question.trim(), language: options.language, topK: Number(options.topK),
    filters: { district: options.district.trim(), category: options.category.trim() },
    history: outgoingHistory(turns), itinerary: Boolean(options.itinerary),
  };
}
