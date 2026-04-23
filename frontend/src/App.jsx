// src/App.jsx
import React, { useState } from 'react';
import { BrowserRouter, Routes, Route, Navigate, NavLink, useNavigate } from 'react-router-dom';
import { StoreProvider, useStore } from './context/StoreContext';
import Auth from './pages/Auth';
import Dashboard from './pages/Dashboard';
import Products from './pages/Products';
import Orders from './pages/Orders';
import Conversations from './pages/Conversations';
import Settings from './pages/Settings';
import SuperAdmin from './pages/SuperAdmin';
import Landing from './pages/Landing';

const ADMIN_NAV = [
  { path: '/dashboard', label: '📊 Dashboard' },
  { path: '/products', label: '🛍️ Produits' },
  { path: '/orders', label: '📦 Commandes' },
  { path: '/conversations', label: '💬 Conversations' },
  { path: '/settings', label: '⚙️ Paramètres' },
];

const SUPER_ADMIN_NAV = [
  { path: '/super-admin', label: '👑 Super Admin' },
];

function Layout() {
  const { token, role, logout } = useStore();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = React.useState(false);

  if (!token) return <Navigate to="/login" replace />;

  const handleLogout = () => { logout(); navigate('/login'); };
  const navItems = role === 'super_admin' ? SUPER_ADMIN_NAV : ADMIN_NAV;

  return (
    <div className="min-h-screen bg-gray-50 flex flex-col lg:flex-row">
      {/* Mobile header */}
      <div className="lg:hidden bg-white border-b border-gray-100 px-4 py-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="text-2xl">🛍️</span>
          <p className="font-bold text-gray-900 text-sm">AutoCommerce</p>
        </div>
        <button onClick={() => setSidebarOpen(!sidebarOpen)} className="text-gray-600 text-xl">☰</button>
      </div>

      {/* Sidebar - Hidden on mobile, visible on lg+ */}
      <aside className={`fixed lg:static inset-y-0 left-0 w-64 bg-white border-r border-gray-100 flex flex-col shadow-lg lg:shadow-sm z-40 transform transition-transform lg:translate-x-0 ${sidebarOpen ? 'translate-x-0' : '-translate-x-full'}`}>
        <div className="p-4 lg:p-6 border-b border-gray-100">
          <div className="flex items-center gap-2 lg:gap-3">
            <span className="text-2xl lg:text-3xl">🛍️</span>
            <div>
              <p className="font-bold text-gray-900 text-xs lg:text-sm">AutoCommerce</p>
              <p className="text-[9px] lg:text-[10px] font-bold text-gray-400 uppercase">V5</p>
            </div>
          </div>
        </div>
        <nav className="flex-1 p-3 lg:p-4 space-y-1">
          {navItems.map(({ path, label }) => (
            <NavLink
              key={path}
              to={path}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-2 lg:gap-3 px-3 lg:px-4 py-2 lg:py-3 rounded-lg text-xs lg:text-sm font-bold transition-all ${
                  isActive
                    ? 'bg-gray-900 text-white'
                    : 'text-gray-500 hover:bg-gray-50 hover:text-gray-900'
                }`
              }
            >
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="p-3 lg:p-4 border-t border-gray-100">
          <div className="mb-3 px-3 py-2 bg-gray-50 rounded-lg">
             <p className="text-[9px] font-bold text-gray-400 uppercase">Rôle</p>
             <p className="text-xs font-bold text-gray-700 capitalize">{role?.replace('_', ' ')}</p>
          </div>
          <button
            onClick={handleLogout}
            className="w-full text-left px-3 py-2 rounded-lg text-xs lg:text-sm text-red-600 hover:bg-red-50 font-bold transition-colors"
          >
            🚪 Déconnexion
          </button>
        </div>
      </aside>

      {/* Overlay for mobile */}
      {sidebarOpen && <div className="fixed inset-0 bg-black/30 z-30 lg:hidden" onClick={() => setSidebarOpen(false)} />}

      {/* Main content */}
      <main className="flex-1 p-4 lg:p-10 overflow-auto bg-white lg:bg-gray-50">
        <Routes>
          {role === 'super_admin' ? (
            <>
              <Route path="/super-admin" element={<SuperAdmin />} />
              <Route path="*" element={<Navigate to="/super-admin" replace />} />
            </>
          ) : (
            <>
              <Route path="/dashboard" element={<Dashboard />} />
              <Route path="/products" element={<Products />} />
              <Route path="/orders" element={<Orders />} />
              <Route path="/conversations" element={<Conversations />} />
              <Route path="/settings" element={<Settings />} />
              <Route path="*" element={<Navigate to="/dashboard" replace />} />
            </>
          )}
        </Routes>
      </main>
    </div>
  );
}

function PublicRoute() {
  const { token, role } = useStore();
  if (token) {
    return <Navigate to={role === 'super_admin' ? "/super-admin" : "/dashboard"} replace />;
  }
  return <Auth />;
}

export default function App() {
  return (
    <StoreProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/login" element={<PublicRoute />} />
          <Route path="/*" element={<Layout />} />
        </Routes>
      </BrowserRouter>
    </StoreProvider>
  );
}
