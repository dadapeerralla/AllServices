import React, { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import api from '../api/axios';
import { useAuth } from '../context/AuthContext';
import { SERVICES } from '../config/services';
import Stars from '../components/Stars';

export default function ProviderDetail() {
  const { serviceKey, id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const svc = SERVICES[serviceKey];
  const [provider, setProvider] = useState(null);
  const [reviews, setReviews] = useState([]);
  const [loading, setLoading] = useState(true);
  const [reviewSort, setReviewSort] = useState('recent');
  const [favActive, setFavActive] = useState(false);
  const [favId, setFavId] = useState(null);
  const [favError, setFavError] = useState('');

  useEffect(() => {
    if (!svc) return;
    setLoading(true);
    Promise.all([
      api.get(`${svc.apiBase}/providers/${id}/`),
      api.get(`${svc.apiBase}/reviews/provider/${id}/`),
    ])
      .then(([pRes, rRes]) => { setProvider(pRes.data); setReviews(rRes.data); })
      .catch(() => setProvider(null))
      .finally(() => setLoading(false));
  }, [svc, id]);

  useEffect(() => {
    if (!user || user.user_type !== 'consumer' || !provider) return;
    const pid = provider.user_details?.id;
    if (!pid) return;
    api.get(`/api/favorites/status/?provider=${pid}`)
      .then((r) => { setFavActive(r.data.favorited); setFavId(r.data.id); })
      .catch(() => {});
  }, [user, provider]);

  const toggleFav = async () => {
    const pid = provider.user_details?.id;
    if (!pid) return;
    setFavError('');
    try {
      if (favActive && favId) {
        await api.delete(`/api/favorites/${favId}/`);
        setFavActive(false); setFavId(null);
      } else {
        const { data } = await api.post('/api/favorites/', { service: serviceKey, provider: pid });
        setFavActive(true); setFavId(data.id);
      }
    } catch {
      setFavError('Could not update saved providers. Please try again.');
    }
  };

  if (!svc) return <div className="container spinner">Service not found.</div>;
  if (loading) return <div className="spinner">Loading provider…</div>;
  if (!provider) return <div className="container" style={{ padding: '80px 0', textAlign: 'center', color: 'var(--muted)' }}>Provider not found.</div>;

  const userDetails = provider.user_details || {};
  const name = [userDetails.first_name, userDetails.last_name].filter(Boolean).join(' ') || userDetails.username || 'Provider';

  const distribution = [5, 4, 3, 2, 1].map((star) => ({
    star,
    count: reviews.filter((r) => Math.round(r.rating) === star).length,
  }));
  const distTotal = reviews.length || 1;
  const sortedReviews = [...reviews].sort((a, b) => {
    if (reviewSort === 'highest') return b.rating - a.rating;
    if (reviewSort === 'lowest') return a.rating - b.rating;
    return new Date(b.created_at) - new Date(a.created_at);
  });

  return (
    <div className="container" style={{ paddingTop: 40, paddingBottom: 80, maxWidth: 840 }}>
      <button onClick={() => navigate(`/service/${serviceKey}`)} style={{ background: 'none', border: 'none', color: 'var(--muted)', fontSize: 14, cursor: 'pointer', marginBottom: 24, padding: 0 }}>
        ← Back to {svc.label}
      </button>

      {/* Header Card */}
      <div className="card" style={{ marginBottom: 20 }}>
        <div style={{ display: 'flex', gap: 20, alignItems: 'flex-start', flexWrap: 'wrap' }}>
          <div style={{ width: 64, height: 64, borderRadius: 12, background: `${svc.color}22`, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 28, flexShrink: 0 }}>
            {svc.icon}
          </div>

          <div style={{ flex: 1 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap', marginBottom: 6 }}>
              <h1 style={{ fontSize: 22, fontWeight: 800, letterSpacing: '-0.5px' }}>{name}</h1>
              {provider.is_verified && <span style={{ fontSize: 11, fontWeight: 700, color: '#10B981', background: 'rgba(16,185,129,0.1)', padding: '3px 10px', borderRadius: 100 }}>✓ Verified</span>}
              {provider.is_available
                ? <span style={{ fontSize: 11, fontWeight: 700, color: 'var(--accent)', background: 'rgba(245,158,11,0.1)', padding: '3px 10px', borderRadius: 100 }}>Available</span>
                : <span style={{ fontSize: 11, fontWeight: 700, color: 'var(--muted)', background: 'var(--surface2)', padding: '3px 10px', borderRadius: 100 }}>Unavailable</span>
              }
            </div>
            <div style={{ fontSize: 14, color: 'var(--muted)', marginBottom: 10 }}>{svc.label} · {userDetails.city}</div>
            <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap', alignItems: 'center' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                <Stars rating={provider.avg_rating} />
                <span style={{ fontSize: 13, color: 'var(--muted)' }}>{Number(provider.avg_rating || 0).toFixed(1)} ({provider.total_reviews} reviews)</span>
              </div>
              {provider.years_experience && <span style={{ fontSize: 13, color: 'var(--muted)' }}>{provider.years_experience} years experience</span>}
            </div>
          </div>

          <div style={{ textAlign: 'right', flexShrink: 0 }}>
            <div style={{ fontSize: 28, fontWeight: 800, color: svc.color, letterSpacing: '-1px' }}>₹{provider.hourly_rate}</div>
            <div style={{ fontSize: 12, color: 'var(--muted)', marginBottom: 16 }}>per hour</div>
            {user?.user_type === 'consumer' && provider.is_available && (
              <button className="btn btn-primary" onClick={() => navigate(`/service/${serviceKey}/book/${id}`)}>Book Now</button>
            )}
            {!user && (
              <button className="btn btn-primary" onClick={() => navigate('/login', { state: { from: `/service/${serviceKey}/provider/${id}` } })}>Login to Book</button>
            )}
            {user?.user_type === 'consumer' && (
              <button className="btn btn-ghost" style={{ width: '100%', justifyContent: 'center', marginTop: 8 }} onClick={toggleFav}>
                <span style={{ fontSize: 16, color: favActive ? '#EF4444' : 'var(--muted)' }}>{favActive ? '♥' : '♡'}</span>
                {favActive ? 'Saved' : 'Save'}
              </button>
            )}
            {favError && <p style={{ fontSize: 11, color: 'var(--danger)', marginTop: 6 }}>{favError}</p>}
          </div>
        </div>

        {provider.bio && (
          <div style={{ marginTop: 20, paddingTop: 20, borderTop: '1px solid var(--border)', fontSize: 14, color: 'var(--muted)', lineHeight: 1.65 }}>
            {provider.bio}
          </div>
        )}

        {/* Service-specific profile details */}
        <div style={{ marginTop: 20, paddingTop: 20, borderTop: '1px solid var(--border)', display: 'flex', flexWrap: 'wrap', gap: 12 }}>
          {svc.profileFields.map((field) => provider[field] !== undefined && provider[field] !== null && (
            <div key={field} style={{ padding: '8px 14px', background: 'var(--surface2)', borderRadius: 'var(--radius-sm)', fontSize: 13 }}>
              <span style={{ color: 'var(--muted)', marginRight: 6 }}>{field.replace(/_/g, ' ')}:</span>
              <span style={{ fontWeight: 600 }}>{String(provider[field])}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Reviews */}
      <div style={{ marginTop: 32 }}>
        <div style={{ display: 'flex', alignItems: 'baseline', gap: 12, marginBottom: 20, paddingBottom: 12, borderBottom: '1px solid var(--border)', flexWrap: 'wrap' }}>
          <span style={{ fontSize: 11, letterSpacing: '0.14em', textTransform: 'uppercase', color: 'var(--accent)', fontWeight: 600 }}>Reviews</span>
          <h2 style={{ fontSize: 20, fontWeight: 800 }}>What Customers Say</h2>
          {reviews.length > 0 && (
            <select value={reviewSort} onChange={(e) => setReviewSort(e.target.value)}
              style={{ marginLeft: 'auto', width: 'auto', fontSize: 13, padding: '6px 10px' }}>
              <option value="recent">Most recent</option>
              <option value="highest">Highest rated</option>
              <option value="lowest">Lowest rated</option>
            </select>
          )}
        </div>

        {reviews.length === 0 ? (
          <div style={{ padding: '40px 0', textAlign: 'center', color: 'var(--muted)' }}>
            <div style={{ fontSize: 32, marginBottom: 12 }}>💬</div>
            <p>No reviews yet. Be the first!</p>
          </div>
        ) : (
          <>
            {/* Rating summary */}
            <div className="card" style={{ marginBottom: 16, display: 'flex', gap: 28, flexWrap: 'wrap', alignItems: 'center' }}>
              <div style={{ textAlign: 'center', minWidth: 120 }}>
                <div style={{ fontSize: 44, fontWeight: 800, lineHeight: 1, color: svc.color, letterSpacing: '-2px' }}>{Number(provider.avg_rating || 0).toFixed(1)}</div>
                <Stars rating={provider.avg_rating} />
                <div style={{ fontSize: 12, color: 'var(--muted)', marginTop: 4 }}>{reviews.length} review{reviews.length === 1 ? '' : 's'}</div>
              </div>
              <div style={{ flex: 1, minWidth: 220, display: 'flex', flexDirection: 'column', gap: 6 }}>
                {distribution.map(({ star, count }) => (
                  <div key={star} style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: 12 }}>
                    <span style={{ color: 'var(--muted)', width: 26 }}>{star}★</span>
                    <div style={{ flex: 1, height: 7, background: 'var(--surface2)', borderRadius: 100, overflow: 'hidden' }}>
                      <div style={{ width: `${(count / distTotal) * 100}%`, height: '100%', background: svc.color, borderRadius: 100 }} />
                    </div>
                    <span style={{ color: 'var(--muted)', width: 24, textAlign: 'right' }}>{count}</span>
                  </div>
                ))}
              </div>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              {sortedReviews.map((r) => (
                <div key={r.id} className="card">
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 8 }}>
                    <div>
                      <span style={{ fontWeight: 700, fontSize: 14, marginRight: 10 }}>{r.reviewer_name}</span>
                      <Stars rating={r.rating} />
                    </div>
                    <span style={{ fontSize: 12, color: 'var(--muted)' }}>{new Date(r.created_at).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })}</span>
                  </div>
                  {r.comment && <p style={{ fontSize: 14, color: 'var(--muted)', lineHeight: 1.6 }}>{r.comment}</p>}
                </div>
              ))}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
