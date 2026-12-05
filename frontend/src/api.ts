
import axios from 'axios';

export const api = axios.create({
  baseURL: '/api',
  withCredentials: true,
  xsrfCookieName: 'csrftoken',
  xsrfHeaderName: 'X-CSRFToken',
  headers: {
    'Content-Type': 'application/json',
  },
});

export async function getCsrfToken(): Promise<void> {
  await api.get('/auth/csrf/');
}

function errorMessages(value: unknown): string[] {
  if (typeof value === 'string') return value.trim() ? [value.trim()] : [];
  if (Array.isArray(value)) return value.flatMap(errorMessages);
  if (value && typeof value === 'object') return Object.values(value).flatMap(errorMessages);
  return [];
}

export function getApiErrorMessage(error: unknown, fallback: string): string {
  if (!axios.isAxiosError(error)) return fallback;

  const response = error.response;
  if (!response) return 'Нет связи с сервером. Проверьте подключение и повторите попытку.';
  if (response.status >= 500) return fallback;

  const data = response.data;
  if (typeof data === 'string' && data.trimStart().startsWith('<')) return fallback;
  return [...new Set(errorMessages(data))].join(' ') || fallback;
}
