import React, { useEffect, useState, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import api from '../api/axios';
import { useAuth } from '../context/AuthContext';
import { SERVICES } from '../config/services';
import Stars from '../components/Stars';

const SORTS = [
  ['', 'Recommended'],
  ['rating', 'Top rated'],
  ['price_asc', 'Price: Low to High'],
  ['price_desc', 'Price: High to Low'],
  ['experience', 'Most experienced'],
  ['newest', 'Newest'],
];

export default function ServiceProviders() {
  const { serviceKey } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const svc = SERVICES[serviceKey];

  const [providers, setProviders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filters, setFilters] = useState({ search: '', city: '', min_rating: '', max_price: '', verified: '', ordering: '' });
  const [geo, setGeo] = useState(null);
  const [radiusKm, setRadiusKm] = useState(25);
  const [geoError, setGeoError] = useState('');
  const [locating, setLocating] = useState(false);
  const [favMap, setFavMap] = useState({});
  const [favError, setFavError] = useState('');
  const [error, setError] = useState('');

  const isConsumer = user?.user_type === 'consumer';

  useEffect(() => {
    if (!isConsumer) return;
    api.get('/api/favorites/')
      .then((r) => {
        const list = Array.isArray(r.data) ? r.data : r.data.results || [];
        const map = {};
        list.forEach((f) => { map[f.provider] = f.id; });
        setFavMap(map);
      })
      .catch(() => {});
  }, [isConsumer]);

  const toggleFav = async (providerUserId) => {
    if (!isConsumer) return;
    setFavError('');
    try {
      if (favMap[providerUserId]) {
        await api.delete(`/api/favorites/${favMap[providerUserId]}/`);
        setFavMap((prev) => { const next = { ...prev }; delete next[providerUserId]; return next; });
      } else {
        const { data } = await api.post('/api/favorites/', { service: serviceKey, provider: providerUserId });
        setFavMap((prev) => ({ ...prev, [providerUserId]: data.id }));
      }
    } catch {
      setFavError('Could not update your saved providers. Please try again.');
    }
  };

  const buildParams = useCallback(() => {
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([k, v]) => { if (v) params.set(k, v); });
    if (geo) { params.set('lat', geo.lat); params.set('lng', geo.lng); params.set('radius_km', radiusKm); }
    return params.toString();
  }, [filters, geo, radiusKm]);

  useEffect(() => {
    if (!svc) return;
    let active = true;
    const controller = new AbortController();
    setLoading(true);
    setError('');
    const qs = buildParams();
    // Debounce so typing in search doesn't fire a request on every keystroke.
    const timer = setTimeout(() => {
      api.get(`${svc.apiBase}/providers/${qs ? '?' + qs : ''}`, { signal: controller.signal })
        .then((r) => {
          if (active) {
            setProviders(Array.isArray(r.data) ? r.data : r.data.results || []);
            setError('');
          }
        })
        .catch((e) => {
          if (active && e.name !== 'CanceledError' && e.name !== 'ERR_CANCELED') {
            setProviders([]);
            setError('Could not load providers. Please try again.');
          }
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    }, 300);
    return () => { active = false; clearTimeout(timer); controller.abort(); };
  }, [svc, buildParams]);

  const useMyLocation = () => {
    setGeoError('');
    if (!navigator.geolocation) { setGeoError('Geolocation is not supported by this browser.'); return; }
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => { setGeo({ lat: pos.coords.latitude.toFixed(6), lng: pos.coords.longitude.toFixed(6) }); setLocating(false); },
      () => { setGeoError('Location permission denied.'); setLocating(false); },
      { enableHighAccuracy: true, timeout: 8000 }
    );
  };

  if (!svc) return (
    <div className="container" style={{ padding: '80px 24px', textAlign: 'center' }}>
      <h2>Service not found</h2>
    </div>
  );

  const setFilter = (name, value) => setFilters((prev) => ({ ...prev, [name]: value }));

  return (
    <div className="container" style={{ paddingTop: 40, paddingBottom: 80 }}>
      {/* Header */}
      <div style={{ marginBottom: 28 }}>
        <button onClick={() => navigate('/')} style={{ background: 'none', border: 'none', color: 'var(--muted)', fontSize: 14, cursor: 'pointer', marginBottom: 16, padding: 0, display: 'flex', alignItems: 'center', gap: 6 }}>
          ← Back to Home
        </button>
        <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
          <span style={{ fontSize: 40 }}>{svc.icon}</span>
          <div>
            <h1 style={{ fontSize: 28, fontWeight: 800, letterSpacing: '-0.5px' }}>{svc.label}</h1>
            <p style={{ color: 'var(--muted)', fontSize: 14, marginTop: 4 }}>{svc.description}</p>
          </div>
        </div>
      </div>

      {/* Search + filters */}
      <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 'var(--radius)', padding: 20, marginBottom: 24 }}>
        <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: 12, marginBottom: 12 }}>
          <input
            placeholder="🔍 Search by name or speciality…"
            value={filters.search}
            onChange={(e) => setFilter('search', e.target.value)}
          />
          <input
            placeholder="City"
            value={filters.city}
            onChange={(e) => setFilter('city', e.target.value)}
          />
        </div>
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', alignItems: 'center' }}>
          <select value={filters.ordering} onChange={(e) => setFilter('ordering', e.target.value)} style={{ width: 'auto', minWidth: 160 }}>
            {SORTS.map(([val, label]) => <option key={val} value={val}>{label}</option>)}
          </select>
          <select value={filters.min_rating} onChange={(e) => setFilter('min_rating', e.target.value)} style={{ width: 'auto', minWidth: 130 }}>
            <option value="">Any rating</option>
            <option value="3">3★ &amp; up</option>
            <option value="4">4★ &amp; up</option>
            <option value="4.5">4.5★ &amp; up</option>
          </select>
          <input type="number" placeholder="Max ₹/hr" value={filters.max_price} onChange={(e) => setFilter('max_price', e.target.value)} style={{ width: 120 }} />
          <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13, color: 'var(--muted)', cursor: 'pointer' }}>
            <input type="checkbox" checked={filters.verified === 'true'} onChange={(e) => setFilter('verified', e.target.checked ? 'true' : '')} style={{ width: 'auto', accentColor: 'var(--accent)' }} />
            Verified only
          </label>

          <button type="button" className={`btn btn-sm ${geo ? 'btn-primary' : 'btn-ghost'}`} onClick={geo ? () => setGeo(null) : useMyLocation} disabled={locating}>
            {locating ? 'Locating…' : geo ? '📍 Near me (on)' : '📍 Near me'}
          </button>
          {geo && (
            <select value={radiusKm} onChange={(e) => setRadiusKm(Number(e.target.value))} style={{ width: 'auto' }}>
              {[5, 10, 25, 50, 100].map((r) => <option key={r} value={r}>Within {r} km</option>)}
            </select>
          )}
          <span style={{ fontSize: 13, color: 'var(--muted)', marginLeft: 'auto' }}>
            {loading ? 'Loading…' : `${providers.length} available`}
          </span>
        </div>
        {(geoError || geo) && (
          <p style={{ fontSize: 12, color: geoError ? 'var(--danger)' : 'var(--muted)', marginTop: 10 }}>
            {geoError || 'Showing providers closest to your current location.'}
          </p>
        )}
        {favError && <p style={{ fontSize: 12, color: 'var(--danger)', marginTop: 10 }}>{favError}</p>}
        {error && <p style={{ fontSize: 13, color: 'var(--danger)', marginTop: 10 }}>{error}</p>}
      </div>

      {/* Provider Grid */}
      {loading ? (
        <div className="spinner">Loading providers…</div>
      ) : providers.length === 0 ? (
        <div style={{ textAlign: 'center', padding: '60px 0', color: 'var(--muted)' }}>
          <div style={{ fontSize: 40, marginBottom: 12 }}>😕</div>
          <p>No {svc.label.toLowerCase()} found. Try changing your filters.</p>
        </div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: 20 }}>
          {providers.map((p) => (
            <ProviderCard key={p.id} provider={p} svc={svc} navigate={navigate} serviceKey={serviceKey}
              isConsumer={isConsumer} favActive={!!favMap[p.user_details?.id]} onToggleFav={() => toggleFav(p.user_details?.id)} />
          ))}
        </div>
      )}
    </div>
  );
}

function ProviderCard({ provider, svc, navigate, serviceKey, isConsumer, favActive, onToggleFav }) {
  const user = provider.user_details || {};
  const name = [user.first_name, user.last_name].filter(Boolean).join(' ') || user.username || 'Provider';

  return (
    <div
      onClick={() => navigate(`/service/${serviceKey}/provider/${provider.id}`)}
      style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 'var(--radius)', padding: 24, cursor: 'pointer', transition: 'all 0.15s', display: 'flex', flexDirection: 'column' }}
      onMouseEnter={(e) => { e.currentTarget.style.borderColor = svc.color; e.currentTarget.style.transform = 'translateY(-2px)'; }}
      onMouseLeave={(e) => { e.currentTarget.style.borderColor = 'var(--border)'; e.currentTarget.style.transform = 'none'; }}
    >
      {/* Avatar + name */}
      <div style={{ display: 'flex', gap: 14, marginBottom: 16, alignItems: 'center' }}>
        <div style={{ width: 48, height: 48, borderRadius: '50%', background: `${svc.color}22`, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 22, flexShrink: 0 }}>
          {svc.icon}
        </div>
        <div style={{ minWidth: 0 }}>
          <div style={{ fontWeight: 700, fontSize: 16 }}>{name}</div>
          <div style={{ fontSize: 12, color: 'var(--muted)' }}>
            {user.city}{provider.distance_km != null ? ` · ${provider.distance_km} km` : ''}
          </div>
        </div>
        <div style={{ marginLeft: 'auto', flexShrink: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
          {provider.is_verified && (
            <span style={{ fontSize: 11, fontWeight: 700, color: '#10B981', background: 'rgba(16,185,129,0.1)', padding: '3px 10px', borderRadius: 100 }}>✓ Verified</span>
          )}
          {isConsumer && (
            <button
              onClick={(e) => { e.stopPropagation(); onToggleFav(); }}
              title={favActive ? 'Remove from saved' : 'Save provider'}
              style={{ background: 'none', border: 'none', fontSize: 20, lineHeight: 1, color: favActive ? '#EF4444' : 'var(--muted)', padding: 0 }}
            >
              {favActive ? '♥' : '♡'}
            </button>
          )}
        </div>
      </div>

      {/* Rating */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12 }}>
                <Stars rating={provider.avg_rating} />
        <span style={{ fontSize: 13, color: 'var(--muted)' }}>
          {Number(provider.avg_rating || 0).toFixed(1)} ({provider.total_reviews} reviews)
        </span>
      </div>

      {/* Bio */}
      {provider.bio && (
        <p style={{ fontSize: 13, color: 'var(--muted)', lineHeight: 1.6, marginBottom: 16, display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
          {provider.bio}
        </p>
      )}

      {/* Profile chips */}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 16 }}>
        {provider.years_experience && (
          <span style={{ fontSize: 12, padding: '3px 10px', background: 'var(--surface2)', borderRadius: 100, color: 'var(--muted)' }}>{provider.years_experience}y exp</span>
        )}
        {svc.profileFields.map((field) => provider[field] && (
          <span key={field} style={{ fontSize: 12, padding: '3px 10px', background: 'var(--surface2)', borderRadius: 100, color: 'var(--muted)', maxWidth: 160, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
            {String(provider[field])}
          </span>
        ))}
      </div>

      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 'auto' }}>
        <span style={{ fontSize: 16, fontWeight: 800, color: svc.color }}>₹{provider.hourly_rate}/hr</span>
        <span style={{ fontSize: 13, color: svc.color, fontWeight: 600 }}>View Profile →</span>
      </div>
    </div>
  );
}
