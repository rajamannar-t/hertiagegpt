// The browser uses relative URLs only. Vite or Spring serves the same origin.
// No API key, model name, or private Python service URL belongs in the client.
export const STATUSES = new Set([
  'success', 'no_context', 'insufficient_evidence', 'query_resolution_error',
  'llm_error', 'citation_error', 'language_error',
]);

const MESSAGES = {
  INVALID_REQUEST: 'Check the required fields and input limits.',
  AUTH_REQUIRED: 'Please sign in again.',
  INVALID_CREDENTIALS: 'Incorrect email or password.',
  EMAIL_IN_USE: 'An account could not be created with these details. Try signing in.',
  CSRF_REQUIRED: 'The security token expired. Refresh and retry.',
  AUTH_DB_UNAVAILABLE: 'The account database is unavailable. Try again later.',
  RAG_UNAVAILABLE: 'The AI service is unavailable or busy. Check both backend services and try again.',
  RAG_TIMEOUT: 'The AI service took too long. Please try a shorter question.',
  RAG_INVALID_RESPONSE: 'The AI service returned an unexpected response. Please try again.',
};

export class ApiError extends Error {
  constructor(message, code, requestId = '', status = 0) {
    super(message);
    this.name = 'ApiError';
    this.code = code;
    this.requestId = requestId;
    this.status = status;
  }
}

export async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(path, {
      ...options, headers: { Accept: 'application/json', ...options.headers },
      cache: 'no-store', credentials: 'same-origin',
    });
  } catch (error) {
    if (error.name === 'AbortError') throw error;
    throw new ApiError('Cannot reach Spring Boot. Check that the backend is running.', 'NETWORK_ERROR');
  }
  const requestId = response.headers.get('X-Request-ID') || '';
  if (response.status === 204) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    // The readiness endpoint returns a structured 503, not necessarily an error object.
    if (path === '/api/ready' && response.status === 503 && data?.status === 'NOT_READY') return data;
    const code = typeof data?.code === 'string' ? data.code : 'HTTP_ERROR';
    throw new ApiError(MESSAGES[code] || 'The backend could not complete this request. Please try again.',
      code, requestId, response.status);
  }
  if (!data || typeof data !== 'object') {
    throw new ApiError('The backend returned invalid data.', 'INVALID_RESPONSE', requestId, response.status);
  }
  return data;
}

export async function checkReadiness(signal) {
  const data = await request('/api/ready', { signal });
  if (!['UP', 'NOT_READY'].includes(data.status) ||
      !Number.isInteger(data.indexedChunks) || !Number.isInteger(data.missingCuratedRecords)) {
    throw new ApiError('The backend readiness response is invalid.', 'INVALID_RESPONSE');
  }
  return data;
}

export function validChatResult(data) {
  return data && typeof data.requestId === 'string' && !!data.requestId &&
    typeof data.answer === 'string' && !!data.answer.trim() &&
    typeof data.retrievalQuery === 'string' && STATUSES.has(data.status) &&
    ['english', 'telugu'].includes(data.answerLanguage) &&
    Number.isInteger(data.retrievedCount) && data.retrievedCount >= 0 &&
    Array.isArray(data.sources) && Array.isArray(data.mapMarkers) &&
    data.sources.length <= data.retrievedCount &&
    data.sources.every((source, i) => source && source.sourceNumber === i + 1 &&
      typeof source.title === 'string' && typeof source.excerpt === 'string') &&
    (data.status === 'success' ? data.sources.length > 0 : !data.sources.length && !data.mapMarkers.length);
}

export async function sendChat(body, signal, csrfToken) {
  const data = await request('/api/chat', {
    method: 'POST', headers: { 'Content-Type': 'application/json', ...(csrfToken ? { 'X-XSRF-TOKEN': csrfToken } : {}) },
    body: JSON.stringify(body), signal,
  });
  if (!validChatResult(data)) throw new ApiError('The backend returned an invalid answer.', 'INVALID_RESPONSE', data.requestId);
  return data;
}

export function externalUrl(value) {
  if (typeof value !== 'string' || !value) return '';
  try {
    const url = new URL(value);
    return ['https:', 'http:'].includes(url.protocol) && !url.username && !url.password ? url.href : '';
  } catch { return ''; }
}
