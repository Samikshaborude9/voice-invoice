import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, LOGOUT_EVENT, TOKEN_KEY, type AuthResult, type AuthUser } from './api'

interface AuthState {
  user: AuthUser | null
  loading: boolean
  accept: (result: AuthResult) => void
  logout: () => void
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null)
  const [loading, setLoading] = useState(() => !!localStorage.getItem(TOKEN_KEY))

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY)
    setUser(null)
  }, [])

  const accept = useCallback((result: AuthResult) => {
    localStorage.setItem(TOKEN_KEY, result.access_token)
    setUser(result.user)
  }, [])

  // Restore the session on page load; a bad / expired token just lands on the sign-in page.
  useEffect(() => {
    if (!localStorage.getItem(TOKEN_KEY)) return
    api
      .me()
      .then(setUser)
      .catch(() => localStorage.removeItem(TOKEN_KEY))
      .finally(() => setLoading(false))
  }, [])

  useEffect(() => {
    window.addEventListener(LOGOUT_EVENT, logout)
    return () => window.removeEventListener(LOGOUT_EVENT, logout)
  }, [logout])

  const value = useMemo(() => ({ user, loading, accept, logout }), [user, loading, accept, logout])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>')
  return ctx
}
