// src/pages/Orders.jsx
import React, { useEffect, useState } from 'react';
import { useStore } from '../context/StoreContext';

const STATUS_OPTIONS = ['', 'pending', 'confirmed', 'paid', 'shipped', 'delivered', 'cancelled'];
const STATUS_LABELS = { pending: '⏳ En attente', confirmed: '✅ Confirmée', paid: '💳 Payée', shipped: '🚚 Expédiée', delivered: '🏠 Livrée', cancelled: '❌ Annulée' };
const STATUS_COLORS = { pending: 'bg-yellow-100 text-yellow-700', confirmed: 'bg-blue-100 text-blue-700', paid: 'bg-green-100 text-green-700', shipped: 'bg-purple-100 text-purple-700', delivered: 'bg-emerald-100 text-emerald-700', cancelled: 'bg-red-100 text-red-700' };

export default function Orders() {
  const { api } = useStore();
  const [orders, setOrders] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [filterStatus, setFilterStatus] = useState('');
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState(null);

  const load = async () => {
    setLoading(true);
    try {
      const params = { page, limit: 20 };
      if (filterStatus) params.status = filterStatus;
      const { data } = await api.get('/orders/', { params });
      setOrders(data.items || []);
      setTotal(data.total || 0);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, [page, filterStatus]);

  const updateStatus = async (orderId, status) => {
    await api.patch(`/orders/${orderId}/status`, { status });
    load();
    if (selected?.id === orderId) setSelected({ ...selected, status });
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-gray-900">Commandes <span className="text-gray-400 text-lg">({total})</span></h1>
        <select value={filterStatus} onChange={e => { setFilterStatus(e.target.value); setPage(1); }}
          className="border border-gray-200 rounded-xl px-3 py-2 text-sm focus:ring-2 focus:ring-indigo-400 outline-none">
          {STATUS_OPTIONS.map(s => <option key={s} value={s}>{s ? STATUS_LABELS[s] : 'Tous les statuts'}</option>)}
        </select>
      </div>

      <div className="bg-white rounded-2xl shadow-sm border border-gray-100 overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 text-gray-500 text-left">
            <tr>
              {['#', 'Statut', 'Articles', 'Total', 'Date', 'Actions'].map(h => (
                <th key={h} className="px-4 py-3 font-medium">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-50">
            {loading ? (
              <tr><td colSpan={6} className="text-center py-8 text-gray-400">Chargement...</td></tr>
            ) : orders.length === 0 ? (
              <tr><td colSpan={6} className="text-center py-8 text-gray-400">Aucune commande</td></tr>
            ) : orders.map(order => (
              <tr key={order.id} className="hover:bg-gray-50 cursor-pointer" onClick={() => setSelected(order)}>
                <td className="px-4 py-3 font-mono text-gray-600">#{order.id}</td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-1 rounded-full text-xs font-medium ${STATUS_COLORS[order.status] || 'bg-gray-100 text-gray-600'}`}>
                    {STATUS_LABELS[order.status] || order.status}
                  </span>
                </td>
                <td className="px-4 py-3 text-gray-500">{order.items?.length || 0} article(s)</td>
                <td className="px-4 py-3 font-semibold">{order.total_amount?.toFixed(3)} TND</td>
                <td className="px-4 py-3 text-gray-400">{new Date(order.created_at).toLocaleDateString('fr-TN')}</td>
                <td className="px-4 py-3">
                  <select value={order.status} onChange={e => { e.stopPropagation(); updateStatus(order.id, e.target.value); }}
                    className="border border-gray-200 rounded-lg px-2 py-1 text-xs outline-none" onClick={e => e.stopPropagation()}>
                    {STATUS_OPTIONS.filter(Boolean).map(s => <option key={s} value={s}>{s}</option>)}
                  </select>
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        {/* Pagination */}
        {total > 20 && (
          <div className="flex justify-center gap-2 p-4">
            {Array.from({ length: Math.ceil(total / 20) }, (_, i) => (
              <button key={i} onClick={() => setPage(i + 1)}
                className={`w-8 h-8 rounded-lg text-sm ${page === i + 1 ? 'bg-indigo-600 text-white' : 'bg-gray-100 hover:bg-gray-200'}`}>
                {i + 1}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Order detail modal */}
      {selected && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4" onClick={() => setSelected(null)}>
          <div className="bg-white rounded-2xl p-6 max-w-lg w-full shadow-2xl" onClick={e => e.stopPropagation()}>
            <div className="flex justify-between items-center mb-4">
              <h2 className="font-bold text-gray-900">Commande #{selected.id}</h2>
              <button onClick={() => setSelected(null)} className="text-gray-400 hover:text-gray-600">✕</button>
            </div>
            <div className="space-y-2 text-sm">
              <p><span className="text-gray-500">Statut:</span> <strong>{selected.status}</strong></p>
              <p><span className="text-gray-500">Total:</span> <strong>{selected.total_amount?.toFixed(3)} TND</strong></p>
              {selected.delivery_address && <p><span className="text-gray-500">Adresse:</span> {selected.delivery_address}</p>}
              {selected.notes && <p><span className="text-gray-500">Notes:</span> {selected.notes}</p>}
              <div className="mt-3">
                <p className="text-gray-500 mb-1">Articles:</p>
                {selected.items?.map((item, i) => (
                  <div key={i} className="flex justify-between py-1 border-b border-gray-50">
                    <span>{item.name} × {item.qty}</span>
                    <span className="font-medium">{(item.unit_price * item.qty).toFixed(3)} TND</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
