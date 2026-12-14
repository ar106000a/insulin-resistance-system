// REST client (SDD §3.1.5: secure API calls).
// - The short-lived access token lives only in memory, never in localStorage,
//   so an injected script cannot steal a persistent credential.
// - The refresh token is an httpOnly cookie set by the server. On a 401 the
//   client refreshes once (single-flight) and retries the original request.
import axios, { AxiosError, type InternalAxiosRequestConfig } from 'axios'
import type { AuthResponse } from '../types'

let accessToken: string | null = null
let onSessionLost: () => void = () => undefined
let refreshing: Promise<AuthResponse | null> | null = null

export const setAccessToken = (t: string | null) => { accessToken = t }
export const setSessionLostHandler = (fn: () => void) => { onSessionLost = fn }

const api = axios.create({ baseURL: '/api', withCredentials: true, timeout: 20000 })

api.interceptors.request.use((config) => {
  if (accessToken) config.headers.Authorization = `Bearer ${accessToken}`
  return config
})

export function refreshSession(): Promise<AuthResponse | null> {
  if (!refreshing) {
    refreshing = axios
      .post<AuthResponse>('/api/auth/refresh', null, { withCredentials: true })
      .then((r) => { accessToken = r.data.access_token; return r.data })
      .catch(() => { accessToken = null; return null })
      .finally(() => { refreshing = null })
  }
  return refreshing
}

type RetryConfig = InternalAxiosRequestConfig & { _retried?: boolean }

api.interceptors.response.use(
  (res) => res,
  async (error: AxiosError) => {
    const config = error.config as RetryConfig | undefined
    const isAuthCall = config?.url?.startsWith('/auth/')
    if (error.response?.status === 401 && config && !config._retried && !isAuthCall) {
      config._retried = true
      const session = await refreshSession()
      if (session) return api(config)
      onSessionLost()
    }
    return Promise.reject(error)
  },
)

export function errorMessage(err: unknown): string {
  const e = err as { response?: { status?: number; data?: { detail?: unknown } }; message?: string; code?: string }
  const detail = e.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((d) => {
        const item = d as { loc?: (string | number)[]; msg?: string }
        const field = item.loc ? String(item.loc[item.loc.length - 1]).replace(/_/g, ' ') : ''
        return `${field}: ${(item.msg ?? 'invalid value').replace(/^Value error, /, '')}`
      })
      .join(' • ')
  }
  if (e.code === 'ECONNABORTED') return 'The server took too long to respond. Please try again.'
  if (!e.response) return 'Cannot reach the server. Check your connection and try again.'
  return 'Something went wrong. Please try again.'
}

export async function downloadFile(url: string, fallbackName: string): Promise<void> {
  const res = await api.get(url, { responseType: 'blob' })
  const disposition = String(res.headers['content-disposition'] ?? '')
  const match = /filename="([^"]+)"/.exec(disposition)
  const href = URL.createObjectURL(res.data as Blob)
  const a = document.createElement('a')
  a.href = href
  a.download = match?.[1] ?? fallbackName
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(href)
}

export default api
