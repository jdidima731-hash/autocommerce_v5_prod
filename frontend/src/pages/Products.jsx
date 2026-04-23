// src/pages/Products.jsx
import React, { useEffect, useState, useRef } from 'react';
import { useStore } from '../context/StoreContext';

export default function Products() {
  const { api } = useStore();
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showAdd, setShowAdd] = useState(false);
  const [visionResult, setVisionResult] = useState(null);
  const [visionLoading, setVisionLoading] = useState(false);
  const [form, setForm] = useState({ name: '', description: '', price: '', stock_qty: '', category: '', image_url: '' });
  const fileRef = useRef();

  const load = async () => {
    try {
      const { data } = await api.get('/products');
      setProducts(data.items || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const handleAdd = async (e) => {
    e.preventDefault();
    await api.post('/products', { ...form, price: parseFloat(form.price), stock_qty: parseInt(form.stock_qty) });
    setShowAdd(false);
    setForm({ name: '', description: '', price: '', stock_qty: '', category: '', image_url: '' });
    load();
  };

  const handleDelete = async (id) => {
    if (!confirm('Supprimer ce produit ?')) return;
    await api.delete(`/products/${id}`);
    load();
  };

  const handleVisionTest = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setVisionLoading(true);
    setVisionResult(null);
    try {
      const fd = new FormData();
      fd.append('file', file);
      const { data } = await api.post('/ai/vision/upload', fd, { headers: { 'Content-Type': 'multipart/form-data' } });
      setVisionResult(data);
    } catch (err) {
      setVisionResult({ error: err.response?.data?.detail || 'Erreur analyse' });
    } finally {
      setVisionLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-gray-900">Produits & Stock</h1>
        <button onClick={() => setShowAdd(!showAdd)} className="bg-indigo-600 text-white px-4 py-2 rounded-xl hover:bg-indigo-700 text-sm font-medium">
          + Ajouter
        </button>
      </div>

      {/* Vision AI Test Panel */}
      <div className="bg-gradient-to-r from-purple-50 to-indigo-50 rounded-2xl p-6 border border-purple-100">
        <h2 className="font-semibold text-purple-900 mb-2">🤖 Test Vision IA</h2>
        <p className="text-sm text-purple-600 mb-4">Télécharge une image produit pour tester la reconnaissance IA + matching stock</p>
        <input ref={fileRef} type="file" accept="image/*" className="hidden" onChange={handleVisionTest} />
        <button onClick={() => fileRef.current?.click()} disabled={visionLoading}
          className="bg-purple-600 text-white px-4 py-2 rounded-xl text-sm hover:bg-purple-700 disabled:opacity-60">
          {visionLoading ? '🔍 Analyse en cours...' : '📷 Choisir une image'}
        </button>

        {visionResult && (
          <div className="mt-4 grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* Vision Analysis */}
            <div className="bg-white rounded-xl p-4">
              <h3 className="font-medium text-gray-700 mb-2">🔬 Analyse Vision</h3>
              {visionResult.vision_analysis ? (
                <div className="space-y-1 text-sm">
                  {Object.entries(visionResult.vision_analysis)
                    .filter(([k]) => !['raw_tokens', 'error'].includes(k))
                    .map(([k, v]) => v && (
                      <div key={k} className="flex gap-2">
                        <span className="text-gray-500 w-28 shrink-0">{k}:</span>
                        <span className="text-gray-900 font-medium">{Array.isArray(v) ? v.join(', ') : String(v)}</span>
                      </div>
                    ))}
                </div>
              ) : <p className="text-red-500 text-sm">{visionResult.error}</p>}
            </div>

            {/* Stock Match */}
            {visionResult.stock_match && (
              <div className="bg-white rounded-xl p-4">
                <h3 className="font-medium text-gray-700 mb-2">📦 Correspondance Stock</h3>
                {visionResult.stock_match.found ? (
                  <div className="space-y-1 text-sm">
                    <p className="font-semibold text-green-700">✅ Produit trouvé</p>
                    <p><span className="text-gray-500">Nom:</span> <strong>{visionResult.stock_match.name}</strong></p>
                    <p><span className="text-gray-500">Prix:</span> <strong>{visionResult.stock_match.price} TND</strong></p>
                    <p><span className="text-gray-500">Stock:</span> <strong>{visionResult.stock_match.stock}</strong></p>
                    <p><span className="text-gray-500">Score:</span> <strong>{(visionResult.stock_match.match_score * 100).toFixed(0)}%</strong></p>
                  </div>
                ) : <p className="text-red-500 text-sm">❌ Aucun produit correspondant</p>}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Add product form */}
      {showAdd && (
        <form onSubmit={handleAdd} className="bg-white rounded-2xl p-6 shadow-sm border border-gray-100 grid grid-cols-2 gap-4">
          <h2 className="col-span-2 font-semibold text-gray-900">Nouveau produit</h2>
          {[['name', 'Nom *', 'text', true], ['price', 'Prix (TND) *', 'number', true], ['stock_qty', 'Stock *', 'number', true], ['category', 'Catégorie', 'text', false], ['image_url', 'URL image', 'text', false]].map(([key, label, type, req]) => (
            <div key={key}>
              <label className="block text-sm text-gray-600 mb-1">{label}</label>
              <input type={type} required={req} value={form[key]} onChange={e => setForm({ ...form, [key]: e.target.value })}
                className="w-full border border-gray-200 rounded-xl px-3 py-2 text-sm focus:ring-2 focus:ring-indigo-400 outline-none" />
            </div>
          ))}
          <div className="col-span-2">
            <label className="block text-sm text-gray-600 mb-1">Description</label>
            <textarea value={form.description} onChange={e => setForm({ ...form, description: e.target.value })} rows={2}
              className="w-full border border-gray-200 rounded-xl px-3 py-2 text-sm focus:ring-2 focus:ring-indigo-400 outline-none" />
          </div>
          <div className="col-span-2 flex gap-3">
            <button type="submit" className="bg-indigo-600 text-white px-6 py-2 rounded-xl text-sm hover:bg-indigo-700">Enregistrer</button>
            <button type="button" onClick={() => setShowAdd(false)} className="text-gray-500 px-4 py-2 rounded-xl text-sm hover:bg-gray-100">Annuler</button>
          </div>
        </form>
      )}

      {/* Products table */}
      <div className="bg-white rounded-2xl shadow-sm border border-gray-100 overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 text-gray-500 text-left">
            <tr>
              {['Produit', 'Catégorie', 'Prix', 'Stock', 'Embedding', 'Actions'].map(h => (
                <th key={h} className="px-4 py-3 font-medium">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-50">
            {loading ? (
              <tr><td colSpan={6} className="text-center py-8 text-gray-400">Chargement...</td></tr>
            ) : products.length === 0 ? (
              <tr><td colSpan={6} className="text-center py-8 text-gray-400">Aucun produit</td></tr>
            ) : products.map(p => (
              <tr key={p.id} className="hover:bg-gray-50">
                <td className="px-4 py-3">
                  <p className="font-medium text-gray-900">{p.name}</p>
                  {p.description && <p className="text-gray-400 text-xs truncate max-w-xs">{p.description}</p>}
                </td>
                <td className="px-4 py-3 text-gray-500">{p.category || '—'}</td>
                <td className="px-4 py-3 font-semibold text-gray-900">{p.price?.toFixed(3)} TND</td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-1 rounded-full text-xs font-medium ${p.stock_qty > 0 ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'}`}>
                    {p.stock_qty}
                  </span>
                </td>
                <td className="px-4 py-3">{p.has_embedding ? '✅' : '⏳'}</td>
                <td className="px-4 py-3">
                  <button onClick={() => handleDelete(p.id)} className="text-red-400 hover:text-red-600 text-xs">Supprimer</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
