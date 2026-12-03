import { createContext, useContext, useEffect, useMemo, useState } from 'react'
import api from '../services/api'

const AuthContext = createContext(null)
const TOKEN_KEY = 'researchmate.accessToken'

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [ready, setReady] = useState(false)

  useEffect(() => {
    const token = window.localStorage.getItem(TOKEN_KEY)
    if (!token) {
      setReady(true)
      return
    }
    api.get('/api/v1/auth/me')
      .then(({ data }) => setUser(data))
      .catch(() => window.localStorage.removeItem(TOKEN_KEY))
      .finally(() => setReady(true))
  }, [])

  async function signIn(email, password) {
    const { data } = await api.post('/api/v1/auth/login', { email, password })
    window.localStorage.setItem(TOKEN_KEY, data.access_token)
    setUser(data.user)
  }

  async function register(email, password) {
    const { data } = await api.post('/api/v1/auth/register', { email, password })
    window.localStorage.setItem(TOKEN_KEY, data.access_token)
    setUser(data.user)
  }

  function signOut() {
    window.localStorage.removeItem(TOKEN_KEY)
    setUser(null)
  }

  const value = useMemo(() => ({ user, ready, signIn, register, signOut }), [user, ready])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used inside AuthProvider')
  return value
}
