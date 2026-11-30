import { createContext, useContext, useMemo, useState, useEffect, ReactNode } from 'react'
import { api, getToken, setToken } from '../api/client'

interface AuthCtx { token: string | null; role: string | null; login: (e: string, p: string) => Promise<void>; register: (e: string, n: string, p: string) => Promise<void>; logout: () => void }
const Ctx = createContext<AuthCtx>(null as any)
const ROLE_KEY = 'fw_role'
localStorage.removeItem(ROLE_KEY)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setTok] = useState<string | null>(getToken())
  const [role, setRole] = useState<string | null>(sessionStorage.getItem(ROLE_KEY))
  const apply = (t: string, r: string) => { setToken(t); sessionStorage.setItem(ROLE_KEY, r); setTok(t); setRole(r) }
  useEffect(() => {
    if (!token) return
    let active = true
    api.get<{role: string}>('/auth/me').then(r => { if (active) { setRole(r.role); sessionStorage.setItem(ROLE_KEY, r.role) } }).catch(() => { if (active) { setToken(null); sessionStorage.removeItem(ROLE_KEY); setTok(null); setRole(null) } })
    return () => { active = false }
  }, [token])
  const value = useMemo<AuthCtx>(() => ({
    token, role,
    login: async (email, password) => { const r = await api.post<any>('/auth/login', { email, password }); apply(r.access_token, r.role) },
    register: async (email, display_name, password) => { const r = await api.post<any>('/auth/register', { email, display_name, password }); apply(r.access_token, r.role) },
    logout: () => { void api.post('/auth/logout').catch(() => {}); setToken(null); sessionStorage.removeItem(ROLE_KEY); setTok(null); setRole(null) },
  }), [token, role])
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}
export const useAuth = () => useContext(Ctx)
export const isStaff = (role: string | null) => role === 'admin' || role === 'moderator'
