// src/pages/Conversations.jsx — P1-C: Historique conversations WhatsApp
import React, { useEffect, useState } from 'react';
import { useStore } from '../context/StoreContext';

const FSM_COLORS = {
  idle: 'bg-gray-100 text-gray-600',
  browsing: 'bg-blue-100 text-blue-700',
  product_shown: 'bg-yellow-100 text-yellow-700',
  awaiting_confirm: 'bg-orange-100 text-orange-700',
  awaiting_delivery: 'bg-purple-100 text-purple-700',
  order_created: 'bg-green-100 text-green-700',
};

const MSG_ICONS = { text: '💬', image: '📷', audio: '🎤', interactive: '🔘' };

export default function Conversations() {
  const { api } = useStore();
  const [customers, setCustomers] = useState([]);
  const [total, setTotal] = useState(0);
  const [selected, setSelected] = useState(null);
  const [messages, setMessages] = useState([]);
  const [fsmLog, setFsmLog] = useState([]);
  const [loading, setLoading] = useState(true);
  const [msgTab, setMsgTab] = useState('messages');
  const [q, setQ] = useState('');

  useEffect(() => { loadCustomers(); }, [q]);

  const loadCustomers = async () => {
    setLoading(true);
    try {
      const { data } = await api.get('/conversations/', { params: { q: q || undefined } });
      setCustomers(data.items || []);
      setTotal(data.total || 0);
    } finally { setLoading(false); }
  };

  const selectCustomer = async (customer) => {
    setSelected(customer);
    setMessages([]);
    setFsmLog([]);
    const [msgRes, fsmRes] = await Promise.all([
      api.get(`/conversations/${customer.id}/messages`),
      api.get(`/conversations/${customer.id}/fsm-log`),
    ]);
    setMessages(msgRes.data.messages || []);
    setFsmLog(fsmRes.data || []);
  };

  const timeAgo = (iso) => {
    if (!iso) return '—';
    const d = new Date(iso);
    const now = new Date();
    const diff = Math.floor((now - d) / 1000);
    if (diff < 60) return `${diff}s`;
    if (diff < 3600) return `${Math.floor(diff / 60)}min`;
    if (diff < 86400) return `${Math.floor(diff / 3600)}h`;
    return d.toLocaleDateString('fr-TN');
  };

  return (
    <div className="flex h-[calc(100vh-8rem)] gap-4">
      {/* Left panel — customer list */}
      <div className="w-72 flex flex-col bg-white rounded-2xl shadow-sm border border-gray-100 overflow-hidden">
        <div className="p-4 border-b border-gray-100">
          <div className="flex items-center justify-between mb-3">
            <h2 className="font-semibold text-gray-900">Conversations <span className="text-gray-400 text-sm">({total})</span></h2>
          </div>
          <input value={q} onChange={e => setQ(e.target.value)}
            placeholder="Rechercher..." className="w-full border border-gray-200 rounded-xl px-3 py-2 text-sm outline-none" />
        </div>
        <div className="flex-1 overflow-y-auto divide-y divide-gray-50">
          {loading ? (
            <p className="text-center text-gray-400 text-sm py-8">Chargement...</p>
          ) : customers.length === 0 ? (
            <p className="text-center text-gray-400 text-sm py-8">Aucune conversation</p>
          ) : customers.map(c => (
            <div key={c.id} onClick={() => selectCustomer(c)}
              className={`px-4 py-3 cursor-pointer hover:bg-gray-50 transition-colors ${selected?.id === c.id ? 'bg-indigo-50' : ''}`}>
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0 flex-1">
                  <p className="font-medium text-gray-900 text-sm truncate">{c.name || c.whatsapp_phone}</p>
                  {c.name && <p className="text-xs text-gray-400 truncate">{c.whatsapp_phone}</p>}
                </div>
                <span className="text-xs text-gray-400 shrink-0">{timeAgo(c.last_message_at)}</span>
              </div>
              <div className="mt-1">
                <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${FSM_COLORS[c.fsm_state] || FSM_COLORS.idle}`}>
                  {c.fsm_state || 'idle'}
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Right panel — messages */}
      <div className="flex-1 flex flex-col bg-white rounded-2xl shadow-sm border border-gray-100 overflow-hidden">
        {!selected ? (
          <div className="flex-1 flex items-center justify-center text-gray-400">
            <div className="text-center">
              <p className="text-4xl mb-2">💬</p>
              <p>Sélectionne une conversation</p>
            </div>
          </div>
        ) : (
          <>
            {/* Header */}
            <div className="px-6 py-4 border-b border-gray-100 flex items-center justify-between">
              <div>
                <p className="font-semibold text-gray-900">{selected.name || selected.whatsapp_phone}</p>
                <p className="text-sm text-gray-400">{selected.whatsapp_phone}</p>
              </div>
              <span className={`text-xs px-3 py-1 rounded-full font-medium ${FSM_COLORS[selected.fsm_state] || FSM_COLORS.idle}`}>
                {selected.fsm_state || 'idle'}
              </span>
            </div>

            {/* Tab bar */}
            <div className="flex gap-1 px-4 py-2 border-b border-gray-50">
              {[['messages', '💬 Messages'], ['fsm', '🔄 FSM Log']].map(([id, label]) => (
                <button key={id} onClick={() => setMsgTab(id)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${msgTab === id ? 'bg-indigo-50 text-indigo-700' : 'text-gray-500 hover:bg-gray-50'}`}>
                  {label}
                </button>
              ))}
            </div>

            {/* Messages */}
            {msgTab === 'messages' && (
              <div className="flex-1 overflow-y-auto p-4 space-y-3">
                {messages.length === 0 ? (
                  <p className="text-center text-gray-400 text-sm py-8">Aucun message</p>
                ) : messages.map(m => (
                  <div key={m.id} className="space-y-1">
                    {/* Client message */}
                    <div className="flex justify-start">
                      <div className="bg-gray-100 rounded-2xl rounded-tl-none px-4 py-2.5 max-w-xs">
                        <p className="text-xs text-gray-400 mb-1">{MSG_ICONS[m.message_type]} {m.message_type}</p>
                        <p className="text-sm text-gray-800">{m.content || '[media]'}</p>
                        {m.ai_analysis && (
                          <div className="mt-1 text-xs text-purple-600 bg-purple-50 rounded-lg px-2 py-1">
                            🤖 {m.ai_analysis.type} — {m.ai_analysis.description_fr || ''}
                          </div>
                        )}
                      </div>
                    </div>
                    {/* AI response */}
                    {m.ai_response && (
                      <div className="flex justify-end">
                        <div className="bg-indigo-600 text-white rounded-2xl rounded-tr-none px-4 py-2.5 max-w-xs">
                          <p className="text-xs text-indigo-200 mb-1">🤖 Agent</p>
                          <p className="text-sm">{m.ai_response}</p>
                        </div>
                      </div>
                    )}
                    <p className="text-xs text-gray-300 text-center">
                      {new Date(m.created_at).toLocaleString('fr-TN')}
                    </p>
                  </div>
                ))}
              </div>
            )}

            {/* FSM log */}
            {msgTab === 'fsm' && (
              <div className="flex-1 overflow-y-auto p-4 space-y-2">
                {fsmLog.length === 0 ? (
                  <p className="text-center text-gray-400 text-sm py-8">Aucune transition enregistrée</p>
                ) : fsmLog.map(log => (
                  <div key={log.id} className="flex items-center gap-3 bg-gray-50 rounded-xl px-4 py-2.5 text-sm">
                    <span className={`px-2 py-0.5 rounded-full text-xs ${FSM_COLORS[log.from_state] || 'bg-gray-100 text-gray-500'}`}>
                      {log.from_state || '—'}
                    </span>
                    <span className="text-gray-400">→</span>
                    <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${FSM_COLORS[log.to_state] || 'bg-gray-100'}`}>
                      {log.to_state}
                    </span>
                    <span className="text-gray-400 text-xs">{log.trigger}</span>
                    {log.order_id && <span className="text-green-600 text-xs font-medium ml-auto">📦 #{log.order_id}</span>}
                    <span className="text-gray-300 text-xs ml-auto">{new Date(log.created_at).toLocaleTimeString('fr-TN')}</span>
                  </div>
                ))}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
