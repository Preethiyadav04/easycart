import apiClient from './client.js';
import {
  bootstrapCsrf as bootstrapSharedCsrf,
  ensureCsrfToken,
} from '../auth/csrf.js';

export async function bootstrapCsrf() {
  return bootstrapSharedCsrf();
}

export async function login(credentials) {
  const response = await apiClient.post('/auth/login/', credentials);
  return response.data;
}

export async function register(data) {
  const response = await apiClient.post('/auth/register/', data);
  return response.data;
}

export async function getCurrentUser(accessToken) {
  const response = await apiClient.get('/auth/me/', {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  return response.data?.user || response.data;
}

export async function refreshAccessToken() {
  const csrfToken = await ensureCsrfToken();
  const response = await apiClient.post(
    '/auth/refresh/',
    {},
    { headers: { 'X-CSRFToken': csrfToken } },
  );
  return response.data;
}

export async function logout() {
  const csrfToken = await ensureCsrfToken();
  const response = await apiClient.post(
    '/auth/logout/',
    {},
    { headers: { 'X-CSRFToken': csrfToken } },
  );
  return response.data;
}
