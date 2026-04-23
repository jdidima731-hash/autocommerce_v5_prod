import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useStore } from '../context/StoreContext';

export default function SuperAdmin() {
  const [stores, setStores] = useState([]);
  const [loading, setLoading] = useState(true);
  const { token } = useStore();

  const fetchStores = async () => {
    try {
      const res = await axios.get('/api/v1/super-admin/stores', {
        headers: { Authorization: `Bearer ${token}` }
      });
      setStores(res.data);
    } catch (err) {
      console.error("Failed to fetch stores", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchStores();
  }, []);

  const updateSubscription = async (storeId, isPaid, subType) => {
    try {
      await axios.put(`/api/v1/super-admin/stores/${storeId}/subscription`, {
        is_paid: isPaid,
        subscription_type: subType
      }, {
        headers: { Authorization: `Bearer ${token}` }
      });
      fetchStores();
    } catch (err) {
      alert("Erreur lors de la mise à jour");
    }
  };

  if (loading) return <div className="p-8">Chargement...</div>;

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-bold text-gray-900">Gestion des Abonnements (Super Admin)</h1>
        <p className="text-gray-500">Gérez les accès et paiements de vos commerçants.</p>
      </header>

      <div className="bg-white rounded-2xl border border-gray-100 overflow-hidden shadow-sm">
        <table className="w-full text-left">
          <thead className="bg-gray-50 border-b border-gray-100">
            <tr>
              <th className="px-6 py-4 text-xs font-semibold text-gray-500 uppercase">Boutique</th>
              <th className="px-6 py-4 text-xs font-semibold text-gray-500 uppercase">Admin Email</th>
              <th className="px-6 py-4 text-xs font-semibold text-gray-500 uppercase">Statut Paiement</th>
              <th className="px-6 py-4 text-xs font-semibold text-gray-500 uppercase">Type d'abonnement</th>
              <th className="px-6 py-4 text-xs font-semibold text-gray-500 uppercase">Expire le</th>
              <th className="px-6 py-4 text-xs font-semibold text-gray-500 uppercase">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {stores.map((store) => (
              <tr key={store.id} className="hover:bg-gray-50 transition-colors">
                <td className="px-6 py-4 font-medium text-gray-900">{store.name}</td>
                <td className="px-6 py-4 text-gray-600">{store.admin_email}</td>
                <td className="px-6 py-4">
                  <button 
                    onClick={() => updateSubscription(store.id, !store.is_paid, store.subscription_type)}
                    className={`px-3 py-1 rounded-full text-xs font-bold ${
                      store.is_paid ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'
                    }`}
                  >
                    {store.is_paid ? 'PAYÉ' : 'NON PAYÉ'}
                  </button>
                </td>
                <td className="px-6 py-4">
                  <select 
                    value={store.subscription_type || ''} 
                    onChange={(e) => updateSubscription(store.id, store.is_paid, e.target.value)}
                    className="text-sm border-gray-200 rounded-lg focus:ring-indigo-500"
                  >
                    <option value="">Aucun</option>
                    <option value="3months">3 Mois</option>
                    <option value="6months">6 Mois</option>
                    <option value="1year">1 An</option>
                  </select>
                </td>
                <td className="px-6 py-4 text-gray-500 text-sm">
                  {store.subscription_expires_at ? new Date(store.subscription_expires_at).toLocaleDateString() : 'N/A'}
                </td>
                <td className="px-6 py-4">
                  <button className="text-indigo-600 hover:text-indigo-900 text-sm font-medium">Détails</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
