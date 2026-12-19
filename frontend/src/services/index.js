import { client, newIdempotencyKey } from './api'
import { authService } from './authService'
import { mockApi } from '../mocks/mockApi'

// Mock unless VITE_API_MODE=real
export const USE_MOCK = import.meta.env.VITE_API_MODE !== 'real'

const get = (url, params) => client.get(url, { params })
const post = (url, body) => client.post(url, body)
const create = (url, body) => client.post(url, body, { headers: { 'Idempotency-Key': newIdempotencyKey() } })

const realApi = {
  auth: authService,
  uploads: { presign: (b) => post('/uploads/presign', b) },
  ai: { extract: (b) => post('/ai/extract', b), explain: (b) => post('/ai/explain-allocation', b) },
  requests: {
    create: (b) => create('/requests', b), list: (q) => get('/requests', q), get: (id) => get(`/requests/${id}`),
    verify: (id, b) => client.patch(`/requests/${id}/verification`, b),
  },
  donations: { create: (b) => create('/donations', b), list: () => get('/donations') },
  inventory: { list: () => get('/inventory'), get: (id) => get(`/inventory/${id}`) },
  allocations: {
    simulate: (b) => post('/allocations/simulate', b), commit: (b) => create('/allocations/commit', b),
    list: () => get('/allocations'), get: (id) => get(`/allocations/${id}`),
  },
  // Deployed (Person 4 handlers, wired by Person 2): deliveries, analytics, map.
  deliveries: {
    create: (b) => create('/deliveries', b), list: () => get('/deliveries'), get: (id) => get(`/deliveries/${id}`),
    updateStatus: (id, b) => client.patch(`/deliveries/${id}/status`, b),
  },
  analytics: { summary: () => get('/analytics/summary'), resources: () => get('/analytics/resources') },
  map: { markers: () => get('/map/markers') },
  audit: { list: () => get('/audit') },
}

export const api = USE_MOCK ? mockApi : realApi
