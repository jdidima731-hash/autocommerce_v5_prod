// src/context/StoreContext.jsx
import React, { createContext, useState, useEffect, useContext, useCallback } from 'react';
import axios from 'axios';

const api = axios.create({ 
  baseURL: import.meta.env.VITE_API_URL || '/api/v1' 
});

// Attach JWT to every request
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// Auto-logout on 401
api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem('token');
      window.location.href = '/login';
    }
    return Promise.reject(err);
  }
);

const StoreCtx = createContext(null);

export function StoreProvider({ children }) {
  const [token, setToken] = useState(localStorage.getItem('token'));
  const [storeId, setStoreId] = useState(localStorage.getItem('store_id'));
  const [role, setRole] = useState(localStorage.getItem('role'));
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const login = useCallback(async (email, password) => {
    setLoading(true);
    setError(null);
    try {
      const { data } = await api.post('/auth/login', { email, password });
      localStorage.setItem('token', data.access_token);
      localStorage.setItem('store_id', data.store_id);
      localStorage.setItem('role', data.role);
      setToken(data.access_token);
      setStoreId(data.store_id);
      setRole(data.role);
      return true;
    } catch (e) {
      setError(e.response?.data?.detail || 'Login failed');
      return false;
    } finally {
      setLoading(false);
    }
  }, []);

  const register = useCallback(async (email, password, storeName) => {
    setLoading(true);
    setError(null);
    try {
      const { data } = await api.post('/auth/register', { email, password, store_name: storeName });
      localStorage.setItem('token', data.access_token);
      localStorage.setItem('store_id', data.store_id);
      localStorage.setItem('role', data.role);
      setToken(data.access_token);
      setStoreId(data.store_id);
      setRole(data.role);
      return true;
    } catch (e) {
      setError(e.response?.data?.detail || 'Registration failed');
      return false;
    } finally {
      setLoading(false);
    }
  }, []);

  const logout = useCallback(() => {
    localStorage.clear();
    setToken(null);
    setStoreId(null);
    setRole(null);
  }, []);

  return (
    <StoreCtx.Provider value={{ token, storeId, role, loading, error, login, register, logout, api }}>
      {children}
    </StoreCtx.Provider>
  );
}

export const useStore = () => {
  const ctx = useContext(StoreCtx);
  if (!ctx) throw new Error('useStore must be used inside StoreProvider');
  return ctx;
};

export { api };
