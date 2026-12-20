import axios from 'axios'
import { ApiError } from './errors'
import { session } from './session'
const root = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '')
export const client = axios.create({ baseURL: `${root}/api/v1`, timeout: 30000 })
client.interceptors.request.use((c) => { if (session.getToken()) c.headers.Authorization = `Bearer ${session.getToken()}`; return c })
client.interceptors.response.use((res) => res.data?.data, (err) => {
  if (err.response?.status === 401 && !err.config?.url?.includes('/auth/demo-login')) window.dispatchEvent(new Event('warmlink:unauthorized'))
  const e = err.response?.data?.error
  return Promise.reject(new ApiError(e?.code ?? 'NETWORK_ERROR', e?.message ?? 'Could not reach the server', e?.details ?? [], err.response?.status ?? 0))
})
export const newIdempotencyKey = () => crypto.randomUUID()
