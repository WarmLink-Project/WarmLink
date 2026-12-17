export const MOCK_ACCESS_CODE = 'demo1234'
const u = (user_id, name, role, organization = null) => ({ user_id, name, role, organization, created_at: '2026-12-17T00:00:00Z' })
export const DEMO_ACCOUNTS = [
  u('USR-1001', 'Demo Requester 1', 'REQUESTER'), u('USR-1002', 'Demo Requester 2', 'REQUESTER'),
  u('USR-2001', 'Demo Donor', 'DONOR'), u('USR-3001', 'Demo NGO', 'NGO', 'WarmLink Demo NGO'),
  u('USR-4001', 'Demo Volunteer 1', 'VOLUNTEER'), u('USR-4002', 'Demo Volunteer 2', 'VOLUNTEER'),
]
