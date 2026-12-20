export const session = {
  getToken: () => localStorage.getItem('warmlink_token'),
  getUser: () => { try { return JSON.parse(localStorage.getItem('warmlink_user')) } catch { return null } },
  save(token, user) { localStorage.setItem('warmlink_token', token); localStorage.setItem('warmlink_user', JSON.stringify(user)) },
  clear() { localStorage.removeItem('warmlink_token'); localStorage.removeItem('warmlink_user') },
}
