// src/pages/Dashboard.jsx
import React, { useEffect, useState } from 'react';
import { useStore } from '../context/StoreContext';

const StatCard = ({ label, value, icon, color }) => (
  <div className="bg-white rounded-2xl p-6 shadow-sm border border-gray-100">
    <div className="flex items-center justify-between mb-3">
      <span className="text-gray-500 text-sm">{label}</span>
      <span className={`text-2xl p-2 rounded-xl ${color}`}>{icon}</span>
    </div>
    <p className="text-3xl font-bold text-gray-900">{value ?? '—'}</p>
  </div>
);

export default function Dashboard() {
  const { api } = useStore();
  const [stats, setStats] = useState(null);
  const [recentOrders, setRecentOrders] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const load = async () => {
      try {
        const [ordersRes] = await Promise.all([
          api.get('/orders/?limit=5'),
        ]);
        setRecentOrders(ordersRes.data.items || []);
        setStats({
          total_orders: ordersRes.data.total,
          pending: ordersRes.data.items?.filter(o => o.status === 'pending').length,
          paid: ordersRes.data.items?.filter(o => o.status === 'paid').length,
        });
      } catch (e) {
        console.error(e);
      } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  const statusColors = {
    pending: 'bg-yellow-100 text-yellow-700',
    confirmed: 'bg-blue-100 text-blue-700',
    paid: 'bg-green-100 text-green-700',
    shipped: 'bg-purple-100 text-purple-700',
    delivered: 'bg-emerald-100 text-emerald-700',
    cancelled: 'bg-red-100 text-red-700',
  };

  if (loading) return (
    <div className="flex items-center justify-center h-64">
      <div className="animate-spin text-4xl">⏳</div>
    </div>
  );

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-gray-900">Tableau de bord</h1>

      {/* Stats */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <StatCard label="Total commandes" value={stats?.total_orders} icon="📦" color="bg-indigo-50" />
        <StatCard label="En attente" value={stats?.pending} icon="⏳" color="bg-yellow-50" />
        <StatCard label="Payées" value={stats?.paid} icon="✅" color="bg-green-50" />
      </div>

      {/* Recent orders */}
      <div className="bg-white rounded-2xl shadow-sm border border-gray-100 overflow-hidden">
        <div className="px-6 py-4 border-b border-gray-100">
          <h2 className="font-semibold text-gray-900">Commandes récentes</h2>
        </div>
        <div className="divide-y divide-gray-50">
          {recentOrders.length === 0 ? (
            <p className="text-center text-gray-400 py-12">Aucune commande pour le moment</p>
          ) : recentOrders.map((order) => (
            <div key={order.id} className="px-6 py-4 flex items-center justify-between">
              <div>
                <p className="font-medium text-gray-900">Commande #{order.id}</p>
                <p className="text-sm text-gray-500">{new Date(order.created_at).toLocaleDateString('fr-TN')}</p>
              </div>
              <div className="text-right">
                <p className="font-semibold text-gray-900">{order.total_amount?.toFixed(3)} TND</p>
                <span className={`text-xs font-medium px-2 py-1 rounded-full ${statusColors[order.status] || 'bg-gray-100 text-gray-600'}`}>
                  {order.status}
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
