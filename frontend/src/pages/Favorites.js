import React, { useEffect, useState, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '../api/axios';
import { inr as formatINR } from '../utils/format';

const inr = (n) => formatINR(n, 0);

export default function Favorites() {
  const navigate = useNavigate();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const fetchAll = useCallback(() => {
    setLoading(true);
    setError('');
    api.get('/api/favorites/')
      .then((r) => {
        setItems(Array.isArray(r.data) ? r.data : r.data.results || []);
        setError('');
      })
      .catch(() => {
        setItems([]);
        setError('Could not load your saved providers. Please try again.');
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => { fetchAll(); }, [fetchAll]);

  const remove = async (id) => {
    setError('');
    try {
      await api.delete(`/api/favorites/${id}/`);
      setItems((prev) => prev.filter((f) => f.id !== id));
    } catch {
      setError('Could not remove this provider. Please try again.');
    }
  };

  if (loading) return <div className="spinner">Loading saved providers…</div>;

  return (
    <div className="container" style={{ paddingTop: 40, paddingBottom: 80 }}>
      <p style={{ fontSize: 11, letterSpacing: '0.18em', textTransform: 'uppercase', color: 'var(--accent)', fontWeight: 600, marginBottom: 8 }}>My Account</p>
      <h1 style={{ fontSize: 28, fontWeight: 800, letterSpacing: '-0.5px', marginBottom: 4 }}>Saved Providers</h1>
      <p style={{ fontSize: 14, color: 'var(--muted)', marginBottom: 32 }}>{items.length} saved</p>

      {error && <div className="error-msg" style={{ marginBottom: 20 }}>{error}</div>}

      {items.length === 0 ? (
        <div style={{ padding: '60px 0', textAlign: 'center', color: 'var(--muted)' }}>
          <div style={{ fontSize: 40, marginBottom: 12 }}>♡</div>
          <p style={{ marginBottom: 16 }}>You haven't saved any providers yet.</p>
          <button className="btn btn-primary" onClick={() => navigate('/')}>Browse Services</button>
        </div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: 20 }}>
          {items.map((f) => {
            const d = f.provider_details;
            return (
              <div key={f.id} className="card">
                <div style={{ display: 'flex', gap: 14, alignItems: 'center', marginBottom: 14 }}>
                  <div style={{ width: 48, height: 48, borderRadius: '50%', background: 'var(--surface2)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 22 }}>
                    {d.service_icon}
                  </div>
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontWeight: 700, fontSize: 16 }}>{d.name}</div>
                    <div style={{ fontSize: 12, color: 'var(--muted)' }}>{d.service_label} · {d.city}</div>
                  </div>
                  {d.is_verified && <span style={{ marginLeft: 'auto', fontSize: 11, fontWeight: 700, color: '#10B981', background: 'rgba(16,185,129,0.1)', padding: '3px 10px', borderRadius: 100 }}>✓</span>}
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14, fontSize: 13, color: 'var(--muted)' }}>
                  <span className="stars">{'★'.repeat(Math.round(d.avg_rating))}{'☆'.repeat(5 - Math.round(d.avg_rating))}</span>
                  {d.avg_rating.toFixed(1)} ({d.total_reviews})
                  {!d.is_available && <span style={{ marginLeft: 'auto', fontSize: 11 }}>Unavailable</span>}
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span style={{ fontSize: 15, fontWeight: 800, color: 'var(--accent)' }}>
                    {d.hourly_rate ? `${inr(d.hourly_rate)}/hr` : `${inr(d.daily_rate)}/day`}
                  </span>
                  <div style={{ display: 'flex', gap: 6 }}>
                    <button className="btn btn-ghost btn-sm" onClick={() => remove(f.id)}>Remove</button>
                    <button className="btn btn-primary btn-sm" onClick={() => navigate(`/service/${f.service}/provider/${d.profile_id}`)}>View</button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
