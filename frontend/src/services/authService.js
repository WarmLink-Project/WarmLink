import { client } from './api'
export const authService = { login: (account_id, access_code) => client.post('/auth/demo-login', { account_id, access_code }), me: () => client.get('/auth/me') }
