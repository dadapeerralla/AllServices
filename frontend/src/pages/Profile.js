import React, { useEffect, useState } from 'react';
import api from '../api/axios';
import { useAuth } from '../context/AuthContext';
import { SERVICES } from '../config/services';

const EXTRA_FIELDS = {
  driver: [
    { name: 'vehicle_type', label: 'Vehicle Type', type: 'select', options: ['hatchback', 'sedan', 'suv', 'van'] },
    { name: 'license_number', label: 'License Number', type: 'text' },
    { name: 'languages', label: 'Languages Spoken', type: 'text' },
  ],
  barber: [
    { name: 'specializations', label: 'Specializations', type: 'text' },
    { name: 'service_radius_km', label: 'Service Radius (km)', type: 'number' },
  ],
  carpenter: [
    { name: 'wood_specialization', label: 'Wood Specialization', type: 'text' },
    { name: 'has_own_tools', label: 'Has Own Tools', type: 'boolean' },
  ],
  electrician: [
    { name: 'license_number', label: 'License Number', type: 'text' },
    { name: 'available_emergency', label: 'Available for Emergencies', type: 'boolean' },
  ],
  lawyer: [
    { name: 'bar_registration', label: 'Bar Registration No.', type: 'text' },
    { name: 'practice_areas', label: 'Practice Areas', type: 'text' },
    { name: 'languages', label: 'Languages', type: 'text' },
  ],
  labourer: [
    { name: 'skills', label: 'Skills', type: 'text' },
  ],
};

export default function Profile() {
  const { user, fetchProfile } = useAuth();
  const [account, setAccount] = useState({ first_name: '', last_name: '', email: '', phone: '', city: '' });
  const [profile, setProfile] = useState(null);
  const [form, setForm] = useState({});
  const [loading, setLoading] = useState(true);
  const [savingAccount, setSavingAccount] = useState(false);
  const [savingProfile, setSavingProfile] = useState(false);
  const [success, setSuccess] = useState('');
  const [error, setError] = useState('');

  const isProvider = user?.user_type === 'provider';
  const svcKey = user?.service_type ? `${user.service_type}s` : null;
  const svc = svcKey ? SERVICES[svcKey] : null;
  const rateField = user?.service_type === 'labourer' ? 'daily_rate' : 'hourly_rate';
  const rateLabel = user?.service_type === 'labourer' ? 'Daily Rate (₹/worker/day)' : 'Hourly Rate (₹)';
  const extras = EXTRA_FIELDS[user?.service_type] || [];

  useEffect(() => {
    if (!user) return;
    setAccount({
      first_name: user.first_name || '', last_name: user.last_name || '',
      email: user.email || '', phone: user.phone || '', city: user.city || '',
    });
    if (!isProvider) { setLoading(false); return; }
    api.get('/api/auth/provider-profile/')
      .then((r) => {
        const p = r.data;
        setProfile(p);
        const f = { is_available: p.is_available, bio: p.bio || '', years_experience: p.years_experience || 0,
          latitude: p.latitude ?? '', longitude: p.longitude ?? '' };
        f[rateField] = p[rateField] ?? '';
        extras.forEach((e) => { f[e.name] = p[e.name]; });
        setForm(f);
      })
      .catch(() => setError('Could not load your provider profile.'))
      .finally(() => setLoading(false));
  }, [user, isProvider, rateField]);

  const flash = (msg) => { setSuccess(msg); setError(''); setTimeout(() => setSuccess(''), 3000); };

  const saveAccount = async (e) => {
    e.preventDefault();
    setSavingAccount(true);
    setError('');
    try {
      await api.patch('/api/auth/profile/', account);
      await fetchProfile();
      flash('Account details updated.');
    } catch {
      setError('Could not save account details.');
    } finally {
      setSavingAccount(false);
    }
  };

  const saveProfile = async (e) => {
    e.preventDefault();
    setSavingProfile(true);
    setError('');
    try {
      const payload = { ...form };
      ['latitude', 'longitude'].forEach((k) => { if (payload[k] === '' || payload[k] == null) delete payload[k]; });
      const { data } = await api.patch('/api/auth/provider-profile/', payload);
      setProfile(data);
      flash('Provider profile updated.');
    } catch {
      setError('Could not save provider profile.');
    } finally {
      setSavingProfile(false);
    }
  };

  const setField = (name, value) => setForm((prev) => ({ ...prev, [name]: value }));

  if (loading) return <div className="spinner">Loading profile…</div>;

  return (
    <div className="container" style={{ paddingTop: 40, paddingBottom: 80, maxWidth: 720 }}>
      <p style={{ fontSize: 11, letterSpacing: '0.18em', textTransform: 'uppercase', color: 'var(--accent)', fontWeight: 600, marginBottom: 8 }}>{isProvider ? 'Provider' : 'Consumer'} Account</p>
      <h1 style={{ fontSize: 28, fontWeight: 800, letterSpacing: '-0.5px', marginBottom: 28 }}>My Profile</h1>

      {success && <div style={{ background: 'rgba(16,185,129,0.1)', border: '1px solid rgba(16,185,129,0.3)', color: 'var(--success)', padding: '10px 14px', borderRadius: 'var(--radius-sm)', marginBottom: 20, fontSize: 14 }}>{success}</div>}
      {error && <div style={{ background: 'rgba(239,68,68,0.1)', border: '1px solid rgba(239,68,68,0.3)', color: 'var(--danger)', padding: '10px 14px', borderRadius: 'var(--radius-sm)', marginBottom: 20, fontSize: 14 }}>{error}</div>}

      {/* Account details */}
      <form onSubmit={saveAccount} className="card" style={{ marginBottom: 20 }}>
        <h2 style={{ fontWeight: 800, fontSize: 16, marginBottom: 4 }}>Account Details</h2>
        <p style={{ fontSize: 13, color: 'var(--muted)', marginBottom: 20 }}>Your name, contact and location.</p>

        <div className="form-row">
          <div className="form-group"><label>First Name</label><input value={account.first_name} onChange={(e) => setAccount({ ...account, first_name: e.target.value })} /></div>
          <div className="form-group"><label>Last Name</label><input value={account.last_name} onChange={(e) => setAccount({ ...account, last_name: e.target.value })} /></div>
        </div>
        <div className="form-group"><label>Email</label><input type="email" value={account.email} onChange={(e) => setAccount({ ...account, email: e.target.value })} /></div>
        <div className="form-row">
          <div className="form-group"><label>Phone</label><input value={account.phone} onChange={(e) => setAccount({ ...account, phone: e.target.value })} /></div>
          <div className="form-group"><label>City</label><input value={account.city} onChange={(e) => setAccount({ ...account, city: e.target.value })} /></div>
        </div>
        <button type="submit" className="btn btn-primary" disabled={savingAccount}>{savingAccount ? 'Saving…' : 'Save Account'}</button>
      </form>

      {/* Provider profile */}
      {isProvider && (
        <form onSubmit={saveProfile} className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4, flexWrap: 'wrap', gap: 8 }}>
            <h2 style={{ fontWeight: 800, fontSize: 16 }}>{svc?.icon} {svc?.label} Profile</h2>
            {profile?.is_verified
              ? <span style={{ fontSize: 12, fontWeight: 700, color: '#10B981', background: 'rgba(16,185,129,0.1)', padding: '4px 12px', borderRadius: 100 }}>✓ Verified</span>
              : <span style={{ fontSize: 12, fontWeight: 700, color: 'var(--muted)', background: 'var(--surface2)', padding: '4px 12px', borderRadius: 100 }}>Not Verified</span>}
          </div>
          <p style={{ fontSize: 13, color: 'var(--muted)', marginBottom: 20 }}>
            {profile?.avg_rating ? `★ ${Number(profile.avg_rating).toFixed(1)} · ${profile.total_reviews} reviews` : 'Set your rates and details to attract more customers.'}
          </p>

          <label style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '12px 14px', border: '1px solid var(--border)', borderRadius: 'var(--radius-sm)', marginBottom: 20, cursor: 'pointer', background: form.is_available ? 'rgba(16,185,129,0.08)' : 'transparent' }}>
            <input type="checkbox" checked={!!form.is_available} onChange={(e) => setField('is_available', e.target.checked)} style={{ width: 'auto', accentColor: 'var(--accent)' }} />
            <span style={{ fontWeight: 600, fontSize: 14 }}>Available for bookings</span>
            <span style={{ fontSize: 12, color: 'var(--muted)', marginLeft: 'auto' }}>{form.is_available ? 'Visible to customers' : 'Hidden from search'}</span>
          </label>

          <div className="form-row">
            <div className="form-group"><label>{rateLabel}</label>
              <input type="number" value={form[rateField] ?? ''} onChange={(e) => setField(rateField, e.target.value)} /></div>
            <div className="form-group"><label>Years Experience</label>
              <input type="number" value={form.years_experience ?? ''} onChange={(e) => setField('years_experience', e.target.value)} /></div>
          </div>

          <div className="form-group"><label>Bio</label>
            <textarea rows={3} value={form.bio || ''} onChange={(e) => setField('bio', e.target.value)} style={{ resize: 'vertical' }} placeholder="Tell customers about your skills…" /></div>

          {extras.map((f) => (
            <div className="form-group" key={f.name}>
              <label>{f.label}</label>
              {f.type === 'select' ? (
                <select value={form[f.name] || ''} onChange={(e) => setField(f.name, e.target.value)}>
                  <option value="">Select</option>
                  {f.options.map((o) => <option key={o} value={o}>{o}</option>)}
                </select>
              ) : f.type === 'boolean' ? (
                <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 14, color: 'var(--muted)', cursor: 'pointer' }}>
                  <input type="checkbox" checked={!!form[f.name]} onChange={(e) => setField(f.name, e.target.checked)} style={{ width: 'auto', accentColor: 'var(--accent)' }} />
                  Yes
                </label>
              ) : (
                <input type={f.type} value={form[f.name] ?? ''} onChange={(e) => setField(f.name, e.target.value)} />
              )}
            </div>
          ))}

          {/* Location */}
          <div style={{ marginTop: 8, paddingTop: 16, borderTop: '1px solid var(--border)' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10, flexWrap: 'wrap', gap: 8 }}>
              <div>
                <div style={{ fontWeight: 700, fontSize: 14 }}>Service Location</div>
                <div style={{ fontSize: 12, color: 'var(--muted)' }}>Used for "near me" search. Optional.</div>
              </div>
              <button type="button" className="btn btn-ghost btn-sm"
                onClick={() => {
                  if (!navigator.geolocation) return;
                  navigator.geolocation.getCurrentPosition(
                    (pos) => { setField('latitude', pos.coords.latitude.toFixed(6)); setField('longitude', pos.coords.longitude.toFixed(6)); },
                    () => setError('Could not access your location.')
                  );
                }}>
                📍 Use my location
              </button>
            </div>
            <div className="form-row">
              <div className="form-group"><label>Latitude</label>
                <input value={form.latitude ?? ''} onChange={(e) => setField('latitude', e.target.value)} placeholder="e.g. 19.0760" /></div>
              <div className="form-group"><label>Longitude</label>
                <input value={form.longitude ?? ''} onChange={(e) => setField('longitude', e.target.value)} placeholder="e.g. 72.8777" /></div>
            </div>
          </div>

          <button type="submit" className="btn btn-primary" disabled={savingProfile}>{savingProfile ? 'Saving…' : 'Save Profile'}</button>
        </form>
      )}
    </div>
  );
}
