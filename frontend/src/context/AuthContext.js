import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import api from '../api/axios';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const fetchProfile = useCallback(async () => {
    try {
      const res = await api.get('/api/auth/profile/');
      setUser(res.data);
    } catch (err) {
      // Only sign out on an auth failure. Transient/network errors must not
      // wipe the session or unrelated localStorage keys.
      if (err.response?.status === 401) {
        localStorage.removeItem('access');
        localStorage.removeItem('refresh');
        setUser(null);
      }
    }
  }, []);

  useEffect(() => {
    if (localStorage.getItem('access')) {
      fetchProfile().finally(() => setLoading(false));
    } else {
      setLoading(false);
    }
  }, [fetchProfile]);

  const login = async (username, password) => {
    const res = await api.post('/api/auth/token/', { username, password });
    localStorage.setItem('access', res.data.access);
    // The refresh token is set as an HttpOnly cookie by the server, so it is
    // deliberately not persisted in JavaScript-accessible storage.
    const profileRes = await api.get('/api/auth/profile/');
    setUser(profileRes.data);
    return profileRes.data;
  };

  const logout = () => {
    // Best-effort: the server blacklists the refresh cookie and clears it.
    api.post('/api/auth/logout/').catch(() => {});
    localStorage.removeItem('access');
    localStorage.removeItem('refresh');
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, fetchProfile }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
