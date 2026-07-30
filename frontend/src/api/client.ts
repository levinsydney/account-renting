import axios from 'axios';

let inMemoryToken: string | null = null;

export const setAccessToken = (token: string | null) => {
  inMemoryToken = token;
  if (typeof window !== 'undefined' && window.sessionStorage) {
    if (token) {
      window.sessionStorage.setItem('access_token', token);
    } else {
      window.sessionStorage.removeItem('access_token');
    }
  }
};

export const getAccessToken = (): string | null => {
  if (!inMemoryToken && typeof window !== 'undefined' && window.sessionStorage) {
    inMemoryToken = window.sessionStorage.getItem('access_token');
  }
  return inMemoryToken;
};

export const clearTokens = () => {
  inMemoryToken = null;
  if (typeof window !== 'undefined') {
    if (window.sessionStorage) window.sessionStorage.removeItem('access_token');
    if (window.localStorage) window.localStorage.removeItem('refresh_token');
  }
};

export const apiClient = axios.create({
  baseURL: '/api/v1',
  headers: {
    'Content-Type': 'application/json',
  },
});

apiClient.interceptors.request.use((config) => {
  const token = getAccessToken();
  if (token && config.headers) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true;
      const refreshToken = typeof window !== 'undefined' && window.localStorage ? window.localStorage.getItem('refresh_token') : null;
      if (refreshToken) {
        try {
          const { data } = await axios.post('/api/v1/users/token/refresh/', {
            refresh: refreshToken,
          });
          setAccessToken(data.access);
          originalRequest.headers.Authorization = `Bearer ${data.access}`;
          return apiClient(originalRequest);
        } catch {
          clearTokens();
          if (typeof window !== 'undefined') window.location.href = '/login';
        }
      } else {
        clearTokens();
      }
    }
    return Promise.reject(error);
  }
);
