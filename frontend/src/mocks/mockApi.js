// In-memory mock of the WarmLink API. Data resets on page refresh.
import { DEMO_ACCOUNTS, MOCK_ACCESS_CODE } from '../constants/demoAccounts'
import { ApiError } from '../services/errors'
import { session } from '../services/session'

const now = () => new Date().toISOString()
const copy = (x) => JSON.parse(JSON.stringify(x))
const fail = (status, code, message) => { throw new ApiError(code, message, [], status) }
const invalid = (m) => fail(400, 'VALIDATION_ERROR', m)
const seq = {}
const nextId = (p) => `${p}-${String((seq[p] = (seq[p] || 0) + 1)).padStart(4, '0')}`

const DEPOTS = {
  'DEP-0001': { depot_name: 'Connaught Place', location: { lat: 28.6315, lng: 77.2167 } },
  'DEP-0002': { depot_name: 'Rohini', location: { lat: 28.738, lng: 77.0822 } },
  'DEP-0003': { depot_name: 'Dwarka', location: { lat: 28.5921, lng: 77.046 } },
}
const db = { requests: [], donations: [], allocations: [], deliveries: [], audit: [] }
db.inventory = Object.entries({ BLANKETS: [40, 30, 20], WINTER_CLOTHES: [25, 15, 10], FOOD: [60, 40, 30] })
  .flatMap(([resource_type, amounts]) => Object.entries(DEPOTS).map(([depot_id, d], i) => ({
    inventory_id: nextId('INV'), resource_type, depot_id, ...d, quantity_available: amounts[i], version: 1, created_at: now(), updated_at: now(),
  })))

const newRequest = (body, requester_id) => ({
  language: 'en', vulnerable_groups: [], image_keys: [], ai_extraction: null, ...copy(body),
  request_id: nextId('REQ'), requester_id,
  items: body.items.map((i) => ({ resource_type: i.resource_type, quantity_requested: +i.quantity_requested, quantity_allocated: 0, quantity_delivered: 0 })),
  status: 'PENDING_VERIFICATION', verification: null, approved_at: null, version: 1, created_at: now(), updated_at: now(),
})
;[['HIGH', 12, 'Old Delhi', 28.6562, 77.241, 'APPROVED'], ['CRITICAL', 40, 'Kashmere Gate', 28.67, 77.25, 'APPROVED'],
  ['MEDIUM', 8, 'Okhla', 28.5355, 77.275, 'APPROVED'], ['HIGH', 20, 'Saket', 28.5244, 77.1855, 'APPROVED'],
  ['LOW', 6, 'Janakpuri', 28.6219, 77.0878, 'PENDING_VERIFICATION'], ['HIGH', 15, 'Rohini', 28.73, 77.11, 'PENDING_VERIFICATION'],
].forEach(([severity, people, area, lat, lng, status], i) => {
  const r = newRequest({ description: `${people} people in ${area} need winter relief`, severity, beneficiaries: people,
    location: { lat, lng, address: area, area_label: area },
    items: [{ resource_type: 'BLANKETS', quantity_requested: people * 2 }, { resource_type: 'FOOD', quantity_requested: people }] }, i % 2 ? 'USR-1002' : 'USR-1001')
  Object.assign(r, { status, approved_at: status === 'APPROVED' ? now() : null })
  db.requests.push(r)
})

// Wraps every call: delay, auth, role check, and a copy so the UI can't mutate the store.
const call = (roles, fn) => async (...args) => {
  await new Promise((r) => setTimeout(r, 250))
  const user = DEMO_ACCOUNTS.find((u) => session.getToken() === `mock.${u.user_id}`)
  if (!user) {
    window.dispatchEvent(new Event('warmlink:unauthorized'))
    fail(401, 'UNAUTHENTICATED', 'Authentication required')
  }
  if (roles.length && !roles.includes(user.role)) fail(403, 'FORBIDDEN', 'You do not have access to this action')
  return copy(fn(user, ...args))
}
const list = (items) => ({ items, count: items.length })
const find = (rows, key, id) => rows.find((r) => r[key] === id) || fail(404, 'NOT_FOUND', `${id} not found`)
const log = (user, action, entity_type, entity_id) =>
  db.audit.unshift({ audit_id: nextId('AUD'), actor_id: user.user_id, actor_role: user.role, action, entity_type, entity_id, created_at: now() })
const sum = (rows) => rows.reduce((a, b) => a + b, 0)
const totals = () => Object.fromEntries(['BLANKETS', 'WINTER_CLOTHES', 'FOOD'].map((t) => [t, sum(db.inventory.filter((r) => r.resource_type === t).map((r) => r.quantity_available))]))
const countBy = (rows, k) => rows.reduce((a, r) => ({ ...a, [r[k]]: (a[r[k]] || 0) + 1 }), {})
const open = (r) => ['APPROVED', 'PARTIALLY_FULFILLED'].includes(r.status)
const SCORE = { CRITICAL: 90, HIGH: 70, MEDIUM: 45, LOW: 20 }

export const mockApi = {
  auth: {
    async login(account_id, access_code) {
      const user = DEMO_ACCOUNTS.find((u) => u.user_id === account_id)
      if (!user || access_code !== MOCK_ACCESS_CODE) fail(401, 'UNAUTHENTICATED', 'Invalid account or access code')
      return { token: `mock.${account_id}`, expires_in: 7200, user }
    },
    me: call([], (user) => ({ user })),
  },
  uploads: {
    presign: call(['REQUESTER', 'VOLUNTEER'], (user, body) => {
      if (!['image/jpeg', 'image/png', 'image/webp'].includes(body.content_type)) invalid('Unsupported image type')
      const allowed = user.role === 'REQUESTER' ? 'REQUEST_EVIDENCE' : 'DELIVERY_PROOF'
      if (body.purpose !== allowed) fail(403, 'FORBIDDEN', 'This account cannot upload for that purpose')
      const s3_key = `${allowed === 'DELIVERY_PROOF' ? 'proof' : 'evidence'}/${user.user_id}/${Date.now()}-${Math.random().toString(16).slice(2, 8)}.jpg`
      return { upload_url: 'mock://upload', fields: { key: s3_key, 'Content-Type': body.content_type }, s3_key, expires_in: 300 }
    }),
  },
  ai: {
    extract: call(['REQUESTER'], () => ({ source: 'FALLBACK', extraction: { beneficiaries: 12, items: [{ resource_type: 'BLANKETS', quantity: 15 }], vulnerable_groups: ['CHILDREN'], severity: 'HIGH', confidence: 0.5, requires_human_verification: true, summary: 'Mock extraction. Please review.' } })),
    explain: call(['NGO'], (_, body) => ({ source: 'TEMPLATE', explanation: `${body.request_id || 'This request'} was ranked by severity (mock explanation).` })),
  },
  requests: {
    create: call(['REQUESTER'], (user, body) => {
      if (!body.items?.length) invalid('At least one item is required')
      const r = newRequest(body, user.user_id)
      db.requests.push(r); log(user, 'REQUEST_CREATED', 'REQUEST', r.request_id)
      return r
    }),
    list: call(['REQUESTER', 'NGO'], (user, q = {}) => list(db.requests.filter((r) =>
      (user.role === 'NGO' || r.requester_id === user.user_id) && (!q.status || r.status === q.status) && (!q.severity || r.severity === q.severity)))),
    get: call(['REQUESTER', 'NGO'], (user, id) => {
      const r = find(db.requests, 'request_id', id)
      if (user.role === 'REQUESTER' && r.requester_id !== user.user_id) fail(403, 'FORBIDDEN', 'Not your request')
      return { ...r, image_urls: (r.image_keys || []).map((k) => `https://picsum.photos/seed/${encodeURIComponent(k)}/480/320`) }
    }),
    verify: call(['NGO'], (user, id, body) => {
      const r = find(db.requests, 'request_id', id)
      if (r.version !== body.version) fail(409, 'STALE_VERSION', 'The record changed; reload and try again')
      if (r.status !== 'PENDING_VERIFICATION') fail(409, 'INVALID_STATE', 'Only a pending request can be verified')
      const ok = body.decision === 'APPROVE'
      const reason = body.reason?.trim() || null
      if (!ok && (reason?.length || 0) < 3) invalid('A reason of 3+ characters is required to reject')
      Object.assign(r, { status: ok ? 'APPROVED' : 'REJECTED', severity: body.severity || r.severity, approved_at: ok ? now() : null,
        verification: { decision: body.decision, verified_by: user.user_id, reason, decided_at: now() }, version: r.version + 1, updated_at: now() })
      log(user, ok ? 'REQUEST_APPROVED' : 'REQUEST_REJECTED', 'REQUEST', id)
      return r
    }),
  },
  donations: {
    create: call(['DONOR'], (user, body) => {
      if (!DEPOTS[body.depot_id]) fail(404, 'NOT_FOUND', 'Depot not found')
      if (!body.items?.length || body.items.some((i) => !(+i.quantity >= 1))) invalid('Each item needs a quantity of 1 or more')
      body.items.forEach((i) => { db.inventory.find((s) => s.depot_id === body.depot_id && s.resource_type === i.resource_type).quantity_available += +i.quantity })
      const d = { note: '', ...copy(body), donation_id: nextId('DON'), donor_id: user.user_id, status: 'RECEIVED', created_at: now() }
      db.donations.unshift(d); log(user, 'DONATION_CREATED', 'DONATION', d.donation_id)
      return d
    }),
    list: call(['DONOR', 'NGO'], (user) => list(db.donations.filter((d) => user.role === 'NGO' || d.donor_id === user.user_id))),
  },
  inventory: {
    list: call(['NGO', 'DONOR'], () => ({ ...list(db.inventory), totals: totals() })),
    get: call(['NGO', 'DONOR'], (_, id) => find(db.inventory, 'inventory_id', id)),
  },
  allocations: {
    // Simple greedy stand-in for AI-Allocation's engine.
    simulate: call(['NGO'], (_, body = {}) => {
      const left = Object.fromEntries(db.inventory.map((s) => [s.inventory_id, s.quantity_available]))
      const ranked = db.requests.filter((r) => open(r) && (!body.request_ids || body.request_ids.includes(r.request_id))).sort((a, b) => SCORE[b.severity] - SCORE[a.severity])
      const allocations = [], unmet = []
      ranked.forEach((r, i) => r.items.forEach((item) => {
        let need = item.quantity_requested - item.quantity_allocated
        db.inventory.filter((s) => s.resource_type === item.resource_type).forEach((s) => {
          const quantity = Math.min(need, left[s.inventory_id])
          if (quantity < 1) return
          need -= quantity; left[s.inventory_id] -= quantity
          allocations.push({ request_id: r.request_id, resource_type: s.resource_type, inventory_id: s.inventory_id, depot_id: s.depot_id, quantity, priority_score: SCORE[r.severity], rank: i + 1 })
        })
        if (need > 0) unmet.push({ request_id: r.request_id, resource_type: item.resource_type, quantity: need })
      }))
      return { solver_used: 'GREEDY', fallback_used: false, fallback_reason: null, objective_value: 0, allocations, unmet,
        request_scores: ranked.map((r, i) => ({ request_id: r.request_id, priority_score: SCORE[r.severity], rank: i + 1, components: {} })),
        remaining_inventory: Object.entries(left).map(([inventory_id, quantity_available]) => ({ inventory_id, quantity_available })), generated_at: now() }
    }),
    commit: call(['NGO'], (user, body) => {
      if (!body.lines?.length) invalid('No lines to commit')
      const stock = {}, need = {}
      body.lines.forEach((l) => {
        const r = find(db.requests, 'request_id', l.request_id)
        if (!open(r)) fail(409, 'INVALID_STATE', `${l.request_id} is not open for allocation`)
        if (find(db.inventory, 'inventory_id', l.inventory_id).resource_type !== l.resource_type || !r.items.some((i) => i.resource_type === l.resource_type)) invalid('Resource does not match')
        stock[l.inventory_id] = (stock[l.inventory_id] || 0) + l.quantity
        const k = `${l.request_id}|${l.resource_type}`
        need[k] = (need[k] || 0) + l.quantity
      })
      const item = (k) => { const [id, t] = k.split('|'); return find(db.requests, 'request_id', id).items.find((i) => i.resource_type === t) }
      if (Object.entries(need).some(([k, q]) => q > item(k).quantity_requested - item(k).quantity_allocated)) fail(409, 'INVALID_STATE', 'Plan allocates more than needed')
      if (Object.entries(stock).some(([id, q]) => q > find(db.inventory, 'inventory_id', id).quantity_available)) fail(409, 'INSUFFICIENT_INVENTORY', 'Not enough stock')
      Object.entries(stock).forEach(([id, q]) => { find(db.inventory, 'inventory_id', id).quantity_available -= q })
      Object.entries(need).forEach(([k, q]) => { item(k).quantity_allocated += q })
      new Set(body.lines.map((l) => l.request_id)).forEach((id) => {
        const r = find(db.requests, 'request_id', id)
        r.status = r.items.every((i) => i.quantity_allocated >= i.quantity_requested) ? 'ALLOCATED' : 'PARTIALLY_FULFILLED'
      })
      const a = { allocation_id: nextId('ALC'), created_by: user.user_id, solver_used: body.solver_used, fallback_used: body.fallback_used, status: 'COMMITTED',
        lines: body.lines.map((l) => ({ explanation: null, ...l, depot_id: find(db.inventory, 'inventory_id', l.inventory_id).depot_id })), created_at: now() }
      db.allocations.unshift(a); log(user, 'ALLOCATION_COMMITTED', 'ALLOCATION', a.allocation_id)
      return a
    }),
    list: call(['NGO'], () => list(db.allocations)),
    get: call(['NGO'], (_, id) => find(db.allocations, 'allocation_id', id)),
  },
  deliveries: {
    create: call(['NGO'], (user, body) => {
      const lines = find(db.allocations, 'allocation_id', body.allocation_id).lines.filter((l) => l.request_id === body.request_id && l.depot_id === body.depot_id)
      if (!lines.length) invalid('Nothing allocated for this request at this depot')
      if (db.deliveries.some((d) => d.allocation_id === body.allocation_id && d.request_id === body.request_id && d.depot_id === body.depot_id)) fail(409, 'ALREADY_EXISTS', 'Delivery already assigned')
      const { lat, lng, address } = find(db.requests, 'request_id', body.request_id).location
      const d = { notes: '', ...body, delivery_id: nextId('DEL'), pickup_location: DEPOTS[body.depot_id].location, drop_location: { lat, lng, address },
        items: lines.map(({ resource_type, quantity }) => ({ resource_type, quantity })), status: 'ASSIGNED',
        status_history: [{ status: 'ASSIGNED', at: now(), by: user.user_id }], proof: null, created_at: now(), updated_at: now() }
      db.deliveries.unshift(d); log(user, 'DELIVERY_ASSIGNED', 'DELIVERY', d.delivery_id)
      return d
    }),
    list: call(['NGO', 'VOLUNTEER'], (user) => list(db.deliveries.filter((d) => user.role === 'NGO' || d.volunteer_id === user.user_id))),
    get: call(['NGO', 'VOLUNTEER'], (user, id) => {
      const d = find(db.deliveries, 'delivery_id', id)
      if (user.role === 'VOLUNTEER' && d.volunteer_id !== user.user_id) fail(403, 'FORBIDDEN', 'Not your delivery')
      return { ...d, proof_url: null }
    }),
    updateStatus: call(['VOLUNTEER'], (user, id, body) => {
      const d = find(db.deliveries, 'delivery_id', id)
      if (d.volunteer_id !== user.user_id) fail(403, 'FORBIDDEN', 'Not your delivery')
      const steps = ['ASSIGNED', 'ACCEPTED', 'PICKED_UP', 'IN_TRANSIT', 'DELIVERED']
      if (steps.indexOf(body.status) !== steps.indexOf(d.status) + 1) fail(409, 'INVALID_TRANSITION', 'Delivery status cannot change that way')
      if (body.status === 'DELIVERED') {
        if (!body.proof_key) invalid('A proof photo is required to mark a delivery as delivered')
        if (!body.proof_key.startsWith(`proof/${user.user_id}/`)) invalid('Invalid proof photo')
        d.proof = { s3_key: body.proof_key, uploaded_at: now() }
      }
      Object.assign(d, { status: body.status, updated_at: now() })
      d.status_history.push({ status: body.status, at: now(), by: user.user_id })
      if (body.status === 'DELIVERED') {
        const r = find(db.requests, 'request_id', d.request_id)
        d.items.forEach((x) => { r.items.find((i) => i.resource_type === x.resource_type).quantity_delivered += x.quantity })
        if (r.items.every((i) => i.quantity_delivered >= i.quantity_requested)) r.status = 'FULFILLED'
      }
      log(user, 'DELIVERY_STATUS_CHANGED', 'DELIVERY', id)
      return d
    }),
  },
  analytics: {
    summary: call(['NGO'], () => {
      const wanted = sum(db.requests.filter((r) => r.status !== 'REJECTED').flatMap((r) => r.items.map((i) => i.quantity_requested)))
      return { requests: { total: db.requests.length, by_status: countBy(db.requests, 'status'), by_severity: countBy(db.requests, 'severity') },
        beneficiaries_total: sum(db.requests.map((r) => r.beneficiaries)), deliveries: { total: db.deliveries.length, by_status: countBy(db.deliveries, 'status') },
        fulfillment_rate: wanted ? sum(db.requests.flatMap((r) => r.items.map((i) => i.quantity_delivered))) / wanted : 0, inventory_totals: totals() }
    }),
    resources: call(['NGO'], () => ({ resources: Object.entries(totals()).map(([resource_type, available]) => {
      const items = db.requests.filter((r) => r.status !== 'REJECTED').flatMap((r) => r.items).filter((i) => i.resource_type === resource_type)
      return { resource_type, available, requested: sum(items.map((i) => i.quantity_requested)), allocated: sum(items.map((i) => i.quantity_allocated)), delivered: sum(items.map((i) => i.quantity_delivered)),
        donated: sum(db.donations.flatMap((d) => d.items).filter((i) => i.resource_type === resource_type).map((i) => +i.quantity)) }
    }) })),
  },
  map: {
    markers: call(['NGO', 'VOLUNTEER'], () => ({ markers: [
      ...db.requests.filter((r) => r.status !== 'REJECTED').map((r) => ({
        marker_id: r.request_id, kind: 'REQUEST', lat: r.location.lat, lng: r.location.lng, label: `${r.beneficiaries} people, ${r.severity}`, severity: r.severity, status: r.status, ref_id: r.request_id })),
      ...Object.entries(DEPOTS).map(([id, d]) => ({ marker_id: id, kind: 'DEPOT', lat: d.location.lat, lng: d.location.lng, label: `${d.depot_name} depot`, severity: null, status: null, ref_id: id })),
      ...db.deliveries.map((d) => ({ marker_id: d.delivery_id, kind: 'DELIVERY', lat: d.drop_location.lat, lng: d.drop_location.lng, label: `Delivery to ${d.drop_location.address}`,
        severity: db.requests.find((r) => r.request_id === d.request_id)?.severity ?? null, status: d.status, ref_id: d.delivery_id })),
    ] })),
  },
  audit: { list: call(['NGO'], () => list(db.audit)) },
}
