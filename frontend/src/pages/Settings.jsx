// src/pages/Settings.jsx — P1-C: Store settings, WhatsApp, Payments, Users
import React, { useEffect, useState } from 'react';
import { useStore } from '../context/StoreContext';

const TABS = [
  { id: 'store', label: '🏪 Boutique' },
  { id: 'whatsapp', label: '💬 WhatsApp' },
  { id: 'payments', label: '💳 Paiements' },
  { id: 'users', label: '👥 Équipe' },
  { id: 'agent', label: '🤖 Agent IA' },
];

const PROVIDERS = ['flouci', 'clix', 'tnpay', 'cash'];

export default function Settings() {
  const { api } = useStore();
  const [tab, setTab] = useState('store');
  const [storeData, setStoreData] = useState(null);
  const [phones, setPhones] = useState([]);
  const [paymentCfg, setPaymentCfg] = useState({});
  const [users, setUsers] = useState([]);
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState(null);

  const showToast = (msg, type = 'success') => {
    setToast({ msg, type });
    setTimeout(() => setToast(null), 3000);
  };

  useEffect(() => { loadAll(); }, []);

  const loadAll = async () => {
    try {
      const [storeRes, phonesRes, payRes, usersRes] = await Promise.all([
        api.get('/settings/store'),
        api.get('/whatsapp/registered-phones'),
        api.get('/settings/payments'),
        api.get('/settings/users'),
      ]);
      setStoreData(storeRes.data);
      setPhones(phonesRes.data || []);
      setPaymentCfg(payRes.data?.providers || {});
      setUsers(usersRes.data || []);
    } catch (e) {
      console.error(e);
    }
  };

  const saveStore = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.patch('/settings/store', storeData);
      showToast('Paramètres sauvegardés ✅');
    } catch { showToast('Erreur lors de la sauvegarde', 'error'); }
    finally { setSaving(false); }
  };

  return (
    <div className="space-y-4 lg:space-y-6">
      <h1 className="text-xl lg:text-2xl font-bold text-gray-900">Paramètres</h1>

      {/* Toast */}
      {toast && (
        <div className={`fixed top-4 right-4 z-50 px-4 py-3 rounded-lg shadow-lg text-white text-sm font-medium ${toast.type === 'error' ? 'bg-red-500' : 'bg-green-500'}`}>
          {toast.msg}
        </div>
      )}

      {/* Tab bar - Responsive */}
      <div className="flex gap-1 bg-gray-100 rounded-lg p-1 overflow-x-auto">
        {TABS.map(t => (
          <button key={t.id} onClick={() => setTab(t.id)}
            className={`px-3 lg:px-4 py-2 rounded-md text-xs lg:text-sm font-medium transition-all whitespace-nowrap ${tab === t.id ? 'bg-white shadow text-gray-900' : 'text-gray-500 hover:text-gray-700'}`}>
            {t.label}
          </button>
        ))}
      </div>

      {/* ── Store tab ── */}
      {tab === 'store' && storeData && (
        <form onSubmit={saveStore} className="bg-white rounded-lg lg:rounded-2xl p-4 lg:p-6 shadow-sm border border-gray-100 space-y-4 max-w-2xl">
          <h2 className="font-semibold text-gray-900 text-sm lg:text-base">Informations boutique</h2>
          {[
            ['name', 'Nom de la boutique', 'text'],
            ['logo_url', 'URL du logo', 'text'],
            ['support_email', 'Email support', 'email'],
            ['stock_api_url', 'URL API stock externe', 'text'],
          ].map(([key, label, type]) => (
            <div key={key}>
              <label className="block text-xs lg:text-sm text-gray-600 mb-1">{label}</label>
              <input type={type} value={storeData[key] || ''} onChange={e => setStoreData({ ...storeData, [key]: e.target.value })}
                className="w-full border border-gray-200 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-gray-300 outline-none" />
            </div>
          ))}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs lg:text-sm text-gray-600 mb-1">Langue</label>
              <select value={storeData.language || 'fr'} onChange={e => setStoreData({ ...storeData, language: e.target.value })}
                className="w-full border border-gray-200 rounded-lg px-3 py-2 text-sm outline-none">
                <option value="fr">Français</option>
                <option value="ar">العربية</option>
              </select>
            </div>
            <div>
              <label className="block text-xs lg:text-sm text-gray-600 mb-1">Timeout conversation (min)</label>
              <input type="number" min="5" max="120" value={storeData.conversation_timeout_min || 30}
                onChange={e => setStoreData({ ...storeData, conversation_timeout_min: parseInt(e.target.value) })}
                className="w-full border border-gray-200 rounded-lg px-3 py-2 text-sm outline-none" />
            </div>
          </div>
          <button type="submit" disabled={saving}
            className="bg-gray-900 text-white px-6 py-2 rounded-lg hover:bg-gray-800 disabled:opacity-60 text-sm font-medium">
            {saving ? 'Sauvegarde...' : 'Sauvegarder'}
          </button>
        </form>
      )}

      {/* ── WhatsApp tab ── */}
      {tab === 'whatsapp' && (
        <div className="space-y-4 max-w-4xl">
          {/* Numéros enregistrés */}
          <div className="bg-white rounded-lg lg:rounded-2xl p-4 lg:p-6 shadow-sm border border-gray-100">
            <h2 className="font-semibold text-gray-900 mb-4 text-sm lg:text-base">Numéros enregistrés</h2>
            {phones.length === 0 ? (
              <p className="text-gray-400 text-sm">Aucun numéro enregistré</p>
            ) : (
              <div className="space-y-2">
                {phones.map((p, i) => (
                  <div key={i} className="flex items-center justify-between bg-gray-50 rounded-lg px-3 lg:px-4 py-2 lg:py-3">
                    <div>
                      <p className="font-medium text-gray-900 text-sm">{p.display_phone || '—'}</p>
                      <p className="text-xs text-gray-400">ID: {p.phone_number_id}</p>
                    </div>
                    <span className="text-green-600 text-xs font-medium bg-green-100 px-2 py-1 rounded-full">✅ Actif</span>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Formulaire enregistrement */}
          <RegisterPhoneForm api={api} onSuccess={() => { loadAll(); showToast('Numéro enregistré ✅'); }} />

          {/* Simulateur WhatsApp */}
          <WhatsAppSimulator storeName={storeData?.name || 'Ma Boutique'} />
        </div>
      )}

      {/* ── Payments tab ── */}
      {tab === 'payments' && (
        <div className="space-y-4 max-w-2xl">
          {PROVIDERS.map(provider => (
            <PaymentProviderCard
              key={provider}
              provider={provider}
              current={paymentCfg[provider]}
              api={api}
              onSave={() => { loadAll(); showToast(`${provider} configuré ✅`); }}
            />
          ))}
        </div>
      )}

      {/* ── Users tab ── */}
      {tab === 'users' && (
        <div className="space-y-4 max-w-2xl">
          <div className="bg-white rounded-lg lg:rounded-2xl p-4 lg:p-6 shadow-sm border border-gray-100">
            <h2 className="font-semibold text-gray-900 mb-4 text-sm lg:text-base">Membres de l'équipe</h2>
            <div className="divide-y divide-gray-50">
              {users.map(u => (
                <div key={u.id} className="flex items-center justify-between py-3">
                  <div>
                    <p className="text-sm font-medium text-gray-900">{u.email}</p>
                    <span className={`text-xs px-2 py-0.5 rounded-full ${u.role === 'admin' ? 'bg-purple-100 text-purple-700' : 'bg-gray-100 text-gray-600'}`}>
                      {u.role}
                    </span>
                  </div>
                  <span className="text-xs text-gray-400">{new Date(u.created_at).toLocaleDateString('fr-TN')}</span>
                </div>
              ))}
            </div>
          </div>
          <InviteUserForm api={api} onSuccess={() => { loadAll(); showToast('Utilisateur invité ✅'); }} />
        </div>
      )}

      {/* ── Agent IA tab ── */}
      {tab === 'agent' && storeData && (
        <form onSubmit={saveStore} className="bg-white rounded-lg lg:rounded-2xl p-4 lg:p-6 shadow-sm border border-gray-100 space-y-4 max-w-2xl">
          <h2 className="font-semibold text-gray-900 text-sm lg:text-base">Configuration Agent IA</h2>
          {[
            ['ai_agent_prompt', 'Prompt personnalisé (instructions supplémentaires)', 4],
            ['order_confirmation_msg', 'Message de confirmation commande', 2],
            ['post_payment_msg', 'Message post-paiement automatique', 2],
          ].map(([key, label, rows]) => (
            <div key={key}>
              <label className="block text-xs lg:text-sm text-gray-600 mb-1">{label}</label>
              <textarea rows={rows} value={storeData[key] || ''}
                onChange={e => setStoreData({ ...storeData, [key]: e.target.value })}
                className="w-full border border-gray-200 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-gray-300 outline-none resize-none"
                placeholder="Laisser vide pour utiliser les messages par défaut" />
            </div>
          ))}
          <button type="submit" disabled={saving}
            className="bg-gray-900 text-white px-6 py-2 rounded-lg hover:bg-gray-800 disabled:opacity-60 text-sm font-medium">
            {saving ? 'Sauvegarde...' : 'Sauvegarder'}
          </button>
        </form>
      )}
    </div>
  );
}

// ── Sub-components ──────────────────────────────────────────────────────────
function RegisterPhoneForm({ api, onSuccess }) {
  const [form, setForm] = useState({ phone_number_id: '', display_phone: '' });
  const [loading, setLoading] = useState(false);
  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try { await api.post('/whatsapp/register-phone', form); onSuccess(); setForm({ phone_number_id: '', display_phone: '' }); }
    catch { alert('Erreur lors de l\'enregistrement'); }
    finally { setLoading(false); }
  };
  return (
    <form onSubmit={handleSubmit} className="bg-white rounded-lg lg:rounded-2xl p-4 lg:p-6 shadow-sm border border-gray-100 space-y-3">
      <h3 className="font-medium text-gray-900 text-sm lg:text-base">Enregistrer un numéro WhatsApp</h3>
      <div>
        <label className="block text-xs lg:text-sm text-gray-600 mb-1">Phone Number ID (Meta)</label>
        <input required value={form.phone_number_id} onChange={e => setForm({ ...form, phone_number_id: e.target.value })}
          className="w-full border border-gray-200 rounded-lg px-3 py-2 text-sm outline-none" placeholder="123456789012345" />
      </div>
      <div>
        <label className="block text-xs lg:text-sm text-gray-600 mb-1">Numéro d'affichage</label>
        <input value={form.display_phone} onChange={e => setForm({ ...form, display_phone: e.target.value })}
          className="w-full border border-gray-200 rounded-lg px-3 py-2 text-sm outline-none" placeholder="+21698765432" />
      </div>
      <button type="submit" disabled={loading} className="bg-green-600 text-white px-5 py-2 rounded-lg text-sm hover:bg-green-700 disabled:opacity-60">
        {loading ? '...' : '➕ Enregistrer'}
      </button>
    </form>
  );
}

function PaymentProviderCard({ provider, current, api, onSave }) {
  const [form, setForm] = useState({ api_key: '', secret_key: '', sandbox: false });
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const icons = { flouci: '🔵', clix: '🟢', tnpay: '🟠', cash: '💵' };
  const handleSave = async (e) => {
    e.preventDefault();
    setLoading(true);
    try { await api.post('/settings/payments', { provider, ...form, enabled: true }); onSave(); setOpen(false); }
    catch { alert('Erreur configuration'); }
    finally { setLoading(false); }
  };
  return (
    <div className="bg-white rounded-lg lg:rounded-2xl shadow-sm border border-gray-100 overflow-hidden">
      <div className="flex items-center justify-between px-4 lg:px-6 py-3 lg:py-4 cursor-pointer" onClick={() => setOpen(!open)}>
        <div className="flex items-center gap-3">
          <span className="text-2xl">{icons[provider]}</span>
          <div>
            <p className="font-semibold text-gray-900 capitalize text-sm">{provider}</p>
            <p className="text-xs text-gray-400">{current ? '✅ Configuré' : '⚠️ Non configuré'}</p>
          </div>
        </div>
        <span className="text-gray-400 text-sm">{open ? '▲' : '▼'}</span>
      </div>
      {open && (
        <form onSubmit={handleSave} className="px-4 lg:px-6 pb-4 space-y-3 border-t border-gray-50">
          {provider !== 'cash' && (
            <>
              <div>
                <label className="block text-xs lg:text-sm text-gray-600 mb-1">API Key</label>
                <input type="password" value={form.api_key} onChange={e => setForm({ ...form, api_key: e.target.value })}
                  className="w-full border border-gray-200 rounded-lg px-3 py-2 text-sm outline-none" placeholder="Laisser vide pour conserver" />
              </div>
              {provider === 'flouci' && (
                <div>
                  <label className="block text-xs lg:text-sm text-gray-600 mb-1">Secret Key</label>
                  <input type="password" value={form.secret_key} onChange={e => setForm({ ...form, secret_key: e.target.value })}
                    className="w-full border border-gray-200 rounded-lg px-3 py-2 text-sm outline-none" />
                </div>
              )}
              <label className="flex items-center gap-2 cursor-pointer">
                <input type="checkbox" checked={form.sandbox} onChange={e => setForm({ ...form, sandbox: e.target.checked })} />
                <span className="text-xs lg:text-sm text-gray-600">Mode sandbox (test)</span>
              </label>
            </>
          )}
          <button type="submit" disabled={loading}
            className="bg-gray-900 text-white px-5 py-2 rounded-lg text-sm hover:bg-gray-800 disabled:opacity-60">
            {loading ? '...' : 'Enregistrer'}
          </button>
        </form>
      )}
    </div>
  );
}

function InviteUserForm({ api, onSuccess }) {
  const [form, setForm] = useState({ email: '', password: '', role: 'viewer' });
  const [loading, setLoading] = useState(false);
  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try { await api.post('/settings/users', form); onSuccess(); setForm({ email: '', password: '', role: 'viewer' }); }
    catch (err) { alert(err.response?.data?.detail || 'Erreur'); }
    finally { setLoading(false); }
  };
  return (
    <form onSubmit={handleSubmit} className="bg-white rounded-lg lg:rounded-2xl p-4 lg:p-6 shadow-sm border border-gray-100 space-y-3">
      <h3 className="font-medium text-gray-900 text-sm lg:text-base">Inviter un membre</h3>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        <div>
          <label className="block text-xs lg:text-sm text-gray-600 mb-1">Email</label>
          <input type="email" required value={form.email} onChange={e => setForm({ ...form, email: e.target.value })}
            className="w-full border border-gray-200 rounded-lg px-3 py-2 text-sm outline-none" />
        </div>
        <div>
          <label className="block text-xs lg:text-sm text-gray-600 mb-1">Mot de passe</label>
          <input type="password" required value={form.password} onChange={e => setForm({ ...form, password: e.target.value })}
            className="w-full border border-gray-200 rounded-lg px-3 py-2 text-sm outline-none" />
        </div>
      </div>
      <div>
        <label className="block text-xs lg:text-sm text-gray-600 mb-1">Rôle</label>
        <select value={form.role} onChange={e => setForm({ ...form, role: e.target.value })}
          className="border border-gray-200 rounded-lg px-3 py-2 text-sm outline-none">
          <option value="viewer">Viewer (lecture seule)</option>
          <option value="admin">Admin (accès complet)</option>
        </select>
      </div>
      <button type="submit" disabled={loading} className="bg-gray-900 text-white px-5 py-2 rounded-lg text-sm hover:bg-gray-800 disabled:opacity-60">
        {loading ? '...' : '➕ Inviter'}
      </button>
    </form>
  );
}

// ── WhatsApp Simulator Component ──────────────────────────────────────────────
function WhatsAppSimulator({ storeName }) {
  const [messages, setMessages] = useState([
    { type: 'user', text: 'Bonjour 👋' },
    { type: 'bot', text: `Bienvenue à ${storeName}! 🎉\n\nComment puis-je vous aider aujourd'hui?` },
  ]);
  const [inputValue, setInputValue] = useState('');

  const handleSendMessage = () => {
    if (!inputValue.trim()) return;
    setMessages([
      ...messages,
      { type: 'user', text: inputValue },
      { type: 'bot', text: 'Merci pour votre message! Notre équipe vous répondra bientôt. 📧' },
    ]);
    setInputValue('');
  };

  return (
    <div className="bg-white rounded-lg lg:rounded-2xl p-4 lg:p-6 shadow-sm border border-gray-100">
      <h3 className="font-semibold text-gray-900 mb-4 text-sm lg:text-base">📱 Simulateur WhatsApp</h3>
      
      {/* Simulateur */}
      <div className="flex flex-col lg:flex-row gap-4">
        {/* Aperçu du téléphone */}
        <div className="flex-1 bg-gradient-to-b from-gray-900 to-gray-800 rounded-3xl p-3 shadow-lg max-w-sm mx-auto lg:mx-0">
          <div className="bg-white rounded-2xl overflow-hidden shadow-xl">
            {/* Header WhatsApp */}
            <div className="bg-green-600 text-white px-4 py-3 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="text-lg">💬</span>
                <div>
                  <p className="font-bold text-sm">{storeName}</p>
                  <p className="text-xs text-green-100">En ligne</p>
                </div>
              </div>
              <div className="flex gap-2 text-lg">📞 ⓘ</div>
            </div>

            {/* Messages */}
            <div className="h-64 bg-gray-50 overflow-y-auto p-3 space-y-3">
              {messages.map((msg, i) => (
                <div key={i} className={`flex ${msg.type === 'user' ? 'justify-end' : 'justify-start'}`}>
                  <div className={`max-w-xs px-3 py-2 rounded-lg text-sm ${
                    msg.type === 'user'
                      ? 'bg-green-100 text-gray-900'
                      : 'bg-white text-gray-900 border border-gray-200'
                  }`}>
                    {msg.text}
                  </div>
                </div>
              ))}
            </div>

            {/* Input */}
            <div className="border-t border-gray-200 px-3 py-2 flex gap-2 bg-white">
              <input
                type="text"
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                onKeyPress={(e) => e.key === 'Enter' && handleSendMessage()}
                placeholder="Tapez un message..."
                className="flex-1 text-sm outline-none"
              />
              <button
                onClick={handleSendMessage}
                className="text-green-600 font-bold text-lg hover:text-green-700"
              >
                ➤
              </button>
            </div>
          </div>
        </div>

        {/* Infos et conseils */}
        <div className="flex-1 space-y-4">
          <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
            <p className="text-xs lg:text-sm font-semibold text-blue-900 mb-2">💡 Conseil</p>
            <p className="text-xs lg:text-sm text-blue-800">
              Ce simulateur montre comment vos clients verront votre boutique sur WhatsApp. Testez différents messages pour améliorer l'expérience utilisateur.
            </p>
          </div>

          <div className="bg-green-50 border border-green-200 rounded-lg p-4">
            <p className="text-xs lg:text-sm font-semibold text-green-900 mb-2">✅ Fonctionnalités</p>
            <ul className="text-xs lg:text-sm text-green-800 space-y-1">
              <li>• Réponses automatiques 24/7</li>
              <li>• Catalogue de produits intégré</li>
              <li>• Paiement sécurisé</li>
              <li>• Suivi de commande en temps réel</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}
