import { createContext, useContext, useEffect, useState } from 'react';
import { authAPI } from '../services/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    authAPI.me().then(({ data }) => setUser(data.user)).catch(() => setUser(null)).finally(() => setLoading(false));
    const handleUnauthorized = () => setUser(null);
    window.addEventListener('finpulse:unauthorized', handleUnauthorized);
    return () => window.removeEventListener('finpulse:unauthorized', handleUnauthorized);
  }, []);
  const login = async (payload) => { const { data } = await authAPI.login(payload); setUser(data.user); };
  const register = async (payload) => { const { data } = await authAPI.register(payload); setUser(data.user); };
  const logout = async () => { await authAPI.logout(); setUser(null); };
  return <AuthContext.Provider value={{ user, loading, login, register, logout }}>{children}</AuthContext.Provider>;
}
export const useAuth = () => useContext(AuthContext);
