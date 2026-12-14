// Session state (SDD §11: JWT access token in memory + rotating refresh cookie).
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import api, { refreshSession, setAccessToken, setSessionLostHandler } from '../api/client'
import type { AuthResponse, User } from '../types'

interface AuthState {
  user: User | null
  ready: boolean
  isAuthed: boolean
  isAdmin: boolean
  startSession: (data: AuthResponse) => void
  updateUser: (u: User) => void
  logout: () => Promise<void>
  clearSession: () => void
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [ready, setReady] = useState(false)

  const clearSession = useCallback(() => {
    setAccessToken(null)
    setUser(null)
  }, [])

  useEffect(() => {
    setSessionLostHandler(clearSession)
    // Restore the session from the httpOnly refresh cookie on page load.
    refreshSession().then((s) => {
      if (s) setUser(s.user)
      setReady(true)
    })
  }, [clearSession])

  const startSession = (data: AuthResponse) => {
    setAccessToken(data.access_token)
    setUser(data.user)
  }

  const logout = async () => {
    try { await api.post('/auth/logout') } catch { /* already signed out */ }
    clearSession()
  }

  return (
    <AuthContext.Provider value={{
      user, ready, isAuthed: !!user, isAdmin: user?.role === 'admin',
      startSession, updateUser: setUser, logout, clearSession,
    }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
