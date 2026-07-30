import { describe, it, expect, vi, beforeEach } from 'vitest';
import { apiClient, setAccessToken, getAccessToken, clearTokens } from './client';

describe('API Client & Token Interceptor', () => {
  beforeEach(() => {
    clearTokens();
    vi.restoreAllMocks();
  });

  it('stores and retrieves access token', () => {
    setAccessToken('test-access-token');
    expect(getAccessToken()).toBe('test-access-token');
  });

  it('clears access token', () => {
    setAccessToken('test-access-token');
    clearTokens();
    expect(getAccessToken()).toBeNull();
  });

  it('attaches Authorization header when access token is present', async () => {
    setAccessToken('my-jwt-token');
    const config = await apiClient.interceptors.request.handlers[0].fulfilled({
      headers: {},
    } as any);

    expect(config.headers['Authorization']).toBe('Bearer my-jwt-token');
  });
});
