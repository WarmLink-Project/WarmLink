import { createContext, useContext, useState } from 'react'
import { api } from '../services'
import { session } from '../services/session'
const Ctx = createContext(null)
export const useAuth = () => useContext(Ctx)
export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => (session.getToken() ? session.getUser() : null))
  const login = async (id, code) => { const d = await api.auth.login(id, code); session.save(d.token, d.user); setUser(d.user) }
  const logout = () => { session.clear(); setUser(null) }
  return <Ctx.Provider value={{ user, login, logout }}>{children}</Ctx.Provider>
}
