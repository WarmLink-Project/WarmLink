import { createContext, useContext, useEffect, useState } from 'react'
import { api } from '../services'
import { session } from '../services/session'
const Ctx = createContext(null)
export const useAuth = () => useContext(Ctx)
export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => (session.getToken() ? session.getUser() : null))
  // True until a saved session has been checked with the server
  const [checking, setChecking] = useState(() => Boolean(session.getToken() && session.getUser()))
  const login = async (id, code) => { const d = await api.auth.login(id, code); session.save(d.token, d.user); setUser(d.user) }
  const logout = () => { session.clear(); setUser(null) }
  // Any 401 from the API (expired or invalid session) sends the person back to login
  useEffect(() => {
    const onExpired = () => { session.clear(); setUser(null) }
    window.addEventListener('warmlink:unauthorized', onExpired)
    return () => window.removeEventListener('warmlink:unauthorized', onExpired)
  }, [])
  // On first load, confirm the saved token is still valid instead of trusting localStorage
  useEffect(() => {
    if (!checking) return undefined
    let cancelled = false
    api.auth.me()
      .then((d) => {
        if (cancelled || !d?.user) return
        session.save(session.getToken(), d.user)
        setUser(d.user)
      })
      .catch((err) => {
        // A 401 already cleared the session through the unauthorized event.
        // For network or server errors keep the saved session so a brief outage does not log anyone out.
        if (!cancelled && err?.status === 401) { session.clear(); setUser(null) }
      })
      .finally(() => { if (!cancelled) setChecking(false) })
    return () => { cancelled = true }
    // Runs once on mount
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  return <Ctx.Provider value={{ user, login, logout, checking }}>{children}</Ctx.Provider>
}
