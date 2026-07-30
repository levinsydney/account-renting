import axios, { type AxiosError, type InternalAxiosRequestConfig } from 'axios'

const API_BASE = import.meta.env.VITE_API_BASE ?? ''

const ACCESS_KEY = 'ar_access'
const REFRESH_KEY = 'ar_refresh'

export function getAccessToken(): string | null {
  return sessionStorage.getItem(ACCESS_KEY)
}

export function getRefreshToken(): string | null {
  return sessionStorage.getItem(REFRESH_KEY)
}

export function setTokens(access: string, refresh: string): void {
  sessionStorage.setItem(ACCESS_KEY, access)
  sessionStorage.setItem(REFRESH_KEY, refresh)
}

export function clearTokens(): void {
  sessionStorage.removeItem(ACCESS_KEY)
  sessionStorage.removeItem(REFRESH_KEY)
}

export const api = axios.create({
  baseURL: `${API_BASE}/api/v1`,
  headers: { 'Content-Type': 'application/json' },
})

api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = getAccessToken()
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

let refreshPromise: Promise<string | null> | null = null

async function refreshAccessToken(): Promise<string | null> {
  const refresh = getRefreshToken()
  if (!refresh) return null
  try {
    const { data } = await axios.post(`${API_BASE}/api/v1/auth/token/refresh/`, {
      refresh,
    })
    const access = data.access as string
    sessionStorage.setItem(ACCESS_KEY, access)
    return access
  } catch {
    clearTokens()
    return null
  }
}

api.interceptors.response.use(
  (res) => res,
  async (error: AxiosError) => {
    const original = error.config
    if (!original || error.response?.status !== 401) {
      return Promise.reject(error)
    }
    // Avoid retry loops on auth endpoints
    if (original.url?.includes('/auth/')) {
      return Promise.reject(error)
    }
    if (!refreshPromise) {
      refreshPromise = refreshAccessToken().finally(() => {
        refreshPromise = null
      })
    }
    const access = await refreshPromise
    if (!access) {
      return Promise.reject(error)
    }
    original.headers.Authorization = `Bearer ${access}`
    return api.request(original)
  },
)

export function apiErrorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const data = err.response?.data
    if (typeof data === 'string') return data
    if (data && typeof data === 'object') {
      if ('detail' in data && typeof data.detail === 'string') return data.detail
      // DRF field errors
      const parts: string[] = []
      for (const [k, v] of Object.entries(data as Record<string, unknown>)) {
        if (Array.isArray(v)) parts.push(`${k}: ${v.join(', ')}`)
        else if (typeof v === 'string') parts.push(`${k}: ${v}`)
      }
      if (parts.length) return parts.join('; ')
    }
    return err.message
  }
  if (err instanceof Error) return err.message
  return 'Unknown error'
}
