import { ApiError, request } from './api.js';

function profile(data) {
  if (!data || typeof data.id !== 'string' || !/^[a-f0-9-]{36}$/.test(data.id) ||
      typeof data.displayName !== 'string' || typeof data.email !== 'string') {
    throw new ApiError('The server returned an invalid account profile.', 'INVALID_RESPONSE');
  }
  return { id: data.id, displayName: data.displayName, email: data.email };
}

export async function csrfToken(signal) {
  // Spring's SPA CSRF support stores this non-secret anti-CSRF value separately from
  // the HttpOnly session cookie. Never persist the authentication token in JavaScript.
  await request('/api/auth/csrf', { signal });
  const cookie = document.cookie.split(';').map(part => part.trim())
    .find(part => part.startsWith('XSRF-TOKEN='));
  if (!cookie) throw new ApiError('Cookies must be enabled to sign in.', 'CSRF_REQUIRED');
  return decodeURIComponent(cookie.slice('XSRF-TOKEN='.length));
}

async function post(path, data, signal) {
  const token = await csrfToken(signal);
  return request(path, {
    method: 'POST', credentials: 'same-origin', signal,
    headers: { 'Content-Type': 'application/json', 'X-XSRF-TOKEN': token },
    body: JSON.stringify(data),
  });
}

export const currentUser = async signal => profile(await request('/api/auth/me', { signal }));
export const register = async (data, signal) => profile(await post('/api/auth/register', data, signal));
export const login = async (data, signal) => profile(await post('/api/auth/login', data, signal));
export const logout = signal => post('/api/auth/logout', {}, signal);
