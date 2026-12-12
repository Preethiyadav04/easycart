import apiClient from '../api/client.js';

const CSRF_COOKIE_NAME = 'csrftoken';

export function getCsrfToken() {
  if (typeof document === 'undefined') {
    return null;
  }

  const cookie = document.cookie
    .split(';')
    .map((item) => item.trim())
    .find((item) => item.startsWith(`${CSRF_COOKIE_NAME}=`));

  if (!cookie) {
    return null;
  }

  try {
    return decodeURIComponent(cookie.slice(CSRF_COOKIE_NAME.length + 1));
  } catch {
    return null;
  }
}

export async function bootstrapCsrf() {
  try {
    await apiClient.get('/auth/csrf/');
  } catch (error) {
    throw new Error('Unable to bootstrap CSRF protection.');
  }

  return getCsrfToken();
}

export async function ensureCsrfToken() {
  const existingToken = getCsrfToken();
  if (existingToken) {
    return existingToken;
  }

  const bootstrappedToken = await bootstrapCsrf();
  if (!bootstrappedToken) {
    throw new Error('CSRF bootstrap completed without a readable csrftoken cookie.');
  }

  return bootstrappedToken;
}
