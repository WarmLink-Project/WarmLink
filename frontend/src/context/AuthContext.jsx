import { createContext, useContext, useEffect, useState } from 'react'
import { api } from '../services'
import { session } from '../services/session'
const Ctx = createContext(null)
export const useAuth = () => useContext(Ctx)
export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => (session.getToken() ? session.getUser() : null))
  const login = async (id, code) => { const d = await api.auth.login(id, code); session.save(d.token, d.user); setUser(d.user) }
  const logout = () => { session.clear(); setUser(null) }
  // Any 401 from the API (expired or invalid session) sends the person back to login
  useEffect(() => {
    const onExpired = () => { session.clear(); setUser(null) }
    window.addEventListener('warmlink:unauthorized', onExpired)
    return () => window.removeEventListener('warmlink:unauthorized', onExpired)
  }, [])
  return <Ctx.Provider value={{ user, login, logout }}>{children}</Ctx.Provider>
}
