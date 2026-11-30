import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import api from '../api/axios';
import { useAuth } from '../context/AuthContext';

export default function Messages() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [conversations, setConversations] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [draft, setDraft] = useState('');
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const bottomRef = useRef(null);

  const activeConv = conversations.find((c) => c.id === activeId) || null;

  const loadConversations = useCallback(async () => {
    const { data } = await api.get('/api/messaging/conversations/');
    const list = Array.isArray(data) ? data : data.results || [];
    setConversations(list);
    return list;
  }, []);

  const loadMessages = useCallback(async (id) => {
    const { data } = await api.get(`/api/messaging/conversations/${id}/messages/`);
    setMessages(Array.isArray(data) ? data : data.results || []);
  }, []);

  // Initial load — optionally start a conversation from ?to=<userId>.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const list = await loadConversations();
        const to = new URLSearchParams(location.search).get('to');
        if (to) {
          const existing = list.find((c) => String(c.other_party_id) === String(to));
          if (existing) {
            setActiveId(existing.id);
          } else {
            const { data } = await api.post('/api/messaging/conversations/', { recipient_id: Number(to) });
            if (!cancelled) {
              const refreshed = await loadConversations();
              const conv = refreshed.find((c) => c.id === data.id) || data;
              setActiveId(conv.id);
            }
          }
        } else if (list.length) {
          setActiveId(list[0].id);
        }
      } catch { /* no-op */ } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => { cancelled = true; };
  }, [location.search]);

  // Load messages whenever the active conversation changes + poll.
  useEffect(() => {
    if (!activeId) return undefined;
    loadMessages(activeId);
    const t = setInterval(() => {
      loadMessages(activeId);
      loadConversations();
    }, 8000);
    return () => clearInterval(t);
  }, [activeId, loadMessages, loadConversations]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const send = async (e) => {
    e.preventDefault();
    const body = draft.trim();
    if (!body || !activeId) return;
    setSending(true);
    setDraft('');
    try {
      await api.post(`/api/messaging/conversations/${activeId}/messages/`, { body });
      await loadMessages(activeId);
      await loadConversations();
    } finally {
      setSending(false);
    }
  };

  if (loading) return <div className="spinner">Loading messages…</div>;

  return (
    <div className="container" style={{ paddingTop: 32, paddingBottom: 40 }}>
      <p style={{ fontSize: 11, letterSpacing: '0.18em', textTransform: 'uppercase', color: 'var(--accent)', fontWeight: 600, marginBottom: 8 }}>Inbox</p>
      <h1 style={{ fontSize: 26, fontWeight: 800, letterSpacing: '-0.5px', marginBottom: 20 }}>Messages</h1>

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(220px, 320px) 1fr', gap: 16, minHeight: 520 }}>
        {/* Conversation list */}
        <div className="card" style={{ padding: 0, overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
          {conversations.length === 0 ? (
            <div style={{ padding: 24, textAlign: 'center', color: 'var(--muted)', fontSize: 13 }}>
              <div style={{ fontSize: 32, marginBottom: 8 }}>💬</div>
              No conversations yet.
            </div>
          ) : (
            <div style={{ overflowY: 'auto', maxHeight: 620 }}>
              {conversations.map((c) => (
                <button
                  key={c.id}
                  onClick={() => setActiveId(c.id)}
                  style={{
                    display: 'block', width: '100%', textAlign: 'left', padding: '12px 16px',
                    borderBottom: '1px solid var(--border)', background: activeId === c.id ? 'rgba(245,158,11,0.08)' : 'transparent',
                    borderLeft: activeId === c.id ? '3px solid var(--accent)' : '3px solid transparent',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                    <span style={{ fontWeight: 700, fontSize: 14, color: 'var(--text)' }}>{c.other_party}</span>
                    {c.unread_count > 0 && (
                      <span style={{ background: 'var(--accent)', color: '#0D0D0F', fontSize: 11, fontWeight: 800, borderRadius: 100, minWidth: 18, height: 18, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '0 5px' }}>
                        {c.unread_count}
                      </span>
                    )}
                  </div>
                  <div style={{ fontSize: 12, color: 'var(--muted)', marginTop: 2, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    {c.last_message ? c.last_message.body : 'No messages yet'}
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Thread */}
        <div className="card" style={{ display: 'flex', flexDirection: 'column', padding: 0, overflow: 'hidden' }}>
          {!activeConv ? (
            <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--muted)', fontSize: 14 }}>
              Select a conversation to start chatting.
            </div>
          ) : (
            <>
              <div style={{ padding: '14px 18px', borderBottom: '1px solid var(--border)', display: 'flex', alignItems: 'center', gap: 10 }}>
                <div style={{ width: 34, height: 34, borderRadius: '50%', background: 'var(--surface2)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontWeight: 800, color: 'var(--accent)' }}>
                  {activeConv.other_party?.[0]?.toUpperCase() || '?'}
                </div>
                <div>
                  <div style={{ fontWeight: 700, fontSize: 14 }}>{activeConv.other_party}</div>
                  <div style={{ fontSize: 12, color: 'var(--muted)' }}>{activeConv.message_count} messages</div>
                </div>
              </div>

              <div style={{ flex: 1, overflowY: 'auto', padding: 18, display: 'flex', flexDirection: 'column', gap: 10, maxHeight: 480 }}>
                {messages.length === 0 ? (
                  <p style={{ color: 'var(--muted)', fontSize: 13, textAlign: 'center', margin: 'auto' }}>Say hello 👋</p>
                ) : messages.map((m) => (
                  <div key={m.id} style={{ alignSelf: m.sender === user?.id ? 'flex-end' : 'flex-start', maxWidth: '75%' }}>
                    <div style={{
                      padding: '9px 13px', borderRadius: 12, fontSize: 14, lineHeight: 1.5,
                      background: m.sender === user?.id ? 'var(--accent)' : 'var(--surface2)',
                      color: m.sender === user?.id ? '#0D0D0F' : 'var(--text)',
                      borderBottomRightRadius: m.sender === user?.id ? 3 : 12,
                      borderBottomLeftRadius: m.sender === user?.id ? 12 : 3,
                    }}>
                      {m.body}
                    </div>
                    <div style={{ fontSize: 10, color: 'var(--muted)', marginTop: 3, textAlign: m.sender === user?.id ? 'right' : 'left' }}>
                      {new Date(m.created_at).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}
                    </div>
                  </div>
                ))}
                <div ref={bottomRef} />
              </div>

              <form onSubmit={send} style={{ display: 'flex', gap: 8, padding: 14, borderTop: '1px solid var(--border)' }}>
                <input value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="Type a message…" style={{ flex: 1 }} />
                <button type="submit" className="btn btn-primary" disabled={sending || !draft.trim()}>{sending ? '…' : 'Send'}</button>
              </form>
            </>
          )}
        </div>
      </div>

      <button className="btn btn-ghost btn-sm" style={{ marginTop: 16 }} onClick={() => navigate('/')}>← Back to Home</button>
    </div>
  );
}
