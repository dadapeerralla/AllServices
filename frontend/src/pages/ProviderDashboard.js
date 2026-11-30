import React, { useEffect, useState, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '../api/axios';
import { useAuth } from '../context/AuthContext';
import { SERVICES } from '../config/services';
import { STATUS_LABELS } from '../utils/format';

const NEXT_STATUS = {
  pending:     { label: 'Confirm Job', value: 'confirmed' },
  confirmed:   { label: 'Start Job',   value: 'in_progress' },
  in_progress: { label: 'Mark Complete', value: 'completed' },
};

function VerificationPanel({ svc, profileVerified, verification, refresh }) {
  const [docs, setDocs] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const submit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError('');
    try {
      await api.post('/api/auth/verification/', { document_details: docs });
      refresh();
    } catch (err) {
      setError(err.response?.data?.non_field_errors?.[0] || 'Could not submit request.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="card" style={{ marginBottom: 28, padding: 20 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8, marginBottom: 4 }}>
        <h2 style={{ fontWeight: 800, fontSize: 16 }}>Provider Verification</h2>
        {profileVerified && <span style={{ fontSize: 12, fontWeight: 700, color: '#10B981', background: 'rgba(16,185,129,0.1)', padding: '4px 12px', borderRadius: 100 }}>✓ Verified</span>}
        {!profileVerified && verification?.status === 'pending' && <span style={{ fontSize: 12, fontWeight: 700, color: 'var(--accent)', background: 'rgba(245,158,11,0.1)', padding: '4px 12px', borderRadius: 100 }}>⏳ Pending Review</span>}
        {!profileVerified && verification?.status === 'rejected' && <span style={{ fontSize: 12, fontWeight: 700, color: '#EF4444', background: 'rgba(239,68,68,0.1)', padding: '4px 12px', borderRadius: 100 }}>Rejected</span>}
      </div>
      {profileVerified ? (
        <p style={{ fontSize: 13, color: 'var(--muted)' }}>Customers can see your verified badge when browsing. Verified providers get more bookings.</p>
      ) : verification?.status === 'pending' ? (
        <p style={{ fontSize: 13, color: 'var(--muted)' }}>Our team is reviewing your documents. You'll be notified once verified.</p>
      ) : (
        <form onSubmit={submit} style={{ marginTop: 12 }}>
          <p style={{ fontSize: 13, color: 'var(--muted)', marginBottom: 10 }}>
            Get a verified badge by submitting your licence / registration numbers for review.
            {verification?.admin_comment && <span style={{ color: '#EF4444' }}> Last note: {verification.admin_comment}</span>}
          </p>
          <div style={{ display: 'flex', gap: 8 }}>
            <input
              value={docs}
              onChange={(e) => setDocs(e.target.value)}
              placeholder="e.g. Driver Licence DL-2020-123456, Aadhaar last 4: 1234"
              required
              style={{ flex: 1, background: 'var(--surface2)', border: '1px solid var(--border)', borderRadius: 'var(--radius-sm)', padding: '10px 12px', color: 'var(--text)', fontSize: 14 }}
            />
            <button type="submit" className="btn btn-primary" disabled={submitting}>{submitting ? 'Submitting…' : 'Submit for Review'}</button>
          </div>
          {error && <p style={{ fontSize: 13, color: '#EF4444', marginTop: 8 }}>{error}</p>}
        </form>
      )}
    </div>
  );
}

export default function ProviderDashboard() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [bookings, setBookings] = useState([]);
  const [payouts, setPayouts] = useState([]);
  const [verification, setVerification] = useState(null);
  const [profileVerified, setProfileVerified] = useState(false);
  const [available, setAvailable] = useState(true);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState('all');

  const svcKey = user?.service_type ? user.service_type + 's' : null;
  const svc = svcKey ? SERVICES[svcKey] : null;

  const fetchAll = useCallback(() => {
    if (!svc) return Promise.resolve();
    return Promise.all([
      api.get(`${svc.apiBase}/bookings/`)
        .then((r) => setBookings(Array.isArray(r.data) ? r.data : r.data.results || []))
        .catch(() => {}),
      api.get('/api/payments/')
        .then((r) => setPayouts(Array.isArray(r.data) ? r.data : []))
        .catch(() => {}),
      api.get('/api/auth/verification/')
        .then((r) => setVerification(Array.isArray(r.data) ? r.data[0] : r.data))
        .catch(() => {}),
      api.get('/api/auth/profile/')
        .then((r) => {
          setProfileVerified(Boolean(r.data?.service_profile?.is_verified));
          setAvailable(r.data?.service_profile ? Boolean(r.data.service_profile.is_available) : true);
        })
        .catch(() => {}),
    ]);
  }, [svc]);

  useEffect(() => {
    fetchAll().finally(() => setLoading(false));
  }, [fetchAll]);

  const toggleAvailability = async () => {
    const prev = available;
    const next = !available;
    setAvailable(next);
    try {
      await api.patch('/api/auth/provider-profile/', { is_available: next });
    } catch {
      setAvailable(prev);
      window.alert('Could not update your availability. Please try again.');
    }
  };

  const updateStatus = async (id, nextValue) => {
    try {
      await api.patch(`${svc.apiBase}/bookings/${id}/`, { status: nextValue });
      fetchAll();
    } catch (err) {
      window.alert(err.response?.data?.detail || 'Could not update the job status.');
    }
  };

  if (!svc) return <div className="container spinner">Could not determine your service type.</div>;
  if (loading) return <div className="spinner">Loading jobs…</div>;

  const filtered = statusFilter === 'all' ? bookings : bookings.filter((b) => b.status === statusFilter);
  const grossEarned = bookings.filter((b) => b.status === 'completed').reduce((s, b) => s + Number(b.total_amount || 0), 0);
  const netPayout = payouts.filter((p) => p.status === 'paid').reduce((s, p) => s + Number(p.provider_payout || 0), 0);
  const activeCount = bookings.filter((b) => ['pending', 'confirmed', 'in_progress'].includes(b.status)).length;

  return (
    <div className="container" style={{ paddingTop: 40, paddingBottom: 80 }}>
      <p style={{ fontSize: 11, letterSpacing: '0.18em', textTransform: 'uppercase', color: 'var(--accent)', fontWeight: 600, marginBottom: 8 }}>Provider Dashboard</p>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 28 }}>
        <span style={{ fontSize: 32 }}>{svc.icon}</span>
        <div>
          <h1 style={{ fontSize: 26, fontWeight: 800, letterSpacing: '-0.5px' }}>My Jobs — {svc.label}</h1>
          <p style={{ fontSize: 14, color: 'var(--muted)' }}>{user?.first_name || user?.username}</p>
        </div>
        <button
          onClick={toggleAvailability}
          className={`btn btn-sm ${available ? 'btn-primary' : 'btn-ghost'}`}
          style={{ marginLeft: 'auto' }}
          title="Toggle whether you appear in customer searches"
        >
          <span style={{ width: 8, height: 8, borderRadius: 100, background: available ? '#0D0D0F' : 'var(--muted)', display: 'inline-block' }} />
          {available ? 'Available' : 'Unavailable'}
        </button>
      </div>

      <VerificationPanel svc={svc} profileVerified={profileVerified} verification={verification} refresh={fetchAll} />

      {/* Stats */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: 12, marginBottom: 28 }}>
        {[
          ['Total Billed', `₹${grossEarned.toFixed(0)}`, 'var(--accent)'],
          ['Collected (net)', `₹${netPayout.toFixed(0)}`, '#10B981'],
          ['Active Jobs', activeCount, '#3B82F6'],
          ['Total Jobs', bookings.length, 'var(--text)'],
        ].map(([label, value, color]) => (
          <div key={label} className="card" style={{ padding: 20 }}>
            <p style={{ fontSize: 11, letterSpacing: '0.1em', textTransform: 'uppercase', color: 'var(--muted)', fontWeight: 600, marginBottom: 8 }}>{label}</p>
            <p style={{ fontSize: 28, fontWeight: 800, color, letterSpacing: '-1px' }}>{value}</p>
          </div>
        ))}
      </div>

      {/* Filter */}
      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 20 }}>
        {['all', 'pending', 'confirmed', 'in_progress', 'completed', 'cancelled'].map((s) => (
          <button key={s} className={`btn btn-sm ${statusFilter === s ? 'btn-primary' : 'btn-ghost'}`}
            style={{ textTransform: 'capitalize' }} onClick={() => setStatusFilter(s)}>
            {s === 'all' ? 'All' : STATUS_LABELS[s]}
          </button>
        ))}
      </div>

      {filtered.length === 0 ? (
        <div style={{ padding: '60px 0', textAlign: 'center', color: 'var(--muted)' }}>
          <div style={{ fontSize: 40, marginBottom: 12 }}>📋</div>
          <p>{statusFilter === 'all' ? 'No jobs yet. Make sure your profile is set to Available.' : `No ${STATUS_LABELS[statusFilter]} jobs.`}</p>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          {filtered.map((b) => {
            const next = NEXT_STATUS[b.status];
            return (
              <div key={b.id} className="card">
                <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap' }}>
                  <div>
                    <div style={{ fontWeight: 700, fontSize: 15, marginBottom: 4 }}>Customer: {b.consumer_name}</div>
                    <div style={{ fontSize: 13, color: 'var(--muted)' }}>
                      {new Date(b.scheduled_at).toLocaleString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })}
                    </div>
                    <div style={{ fontSize: 13, color: 'var(--muted)', marginTop: 2 }}>📍 {b.address}, {b.city}</div>
                    {Object.entries(b).filter(([k]) => !['id','consumer','consumer_name','address','city','scheduled_at','status','notes','total_amount','created_at','updated_at','has_review'].includes(k) && !k.endsWith('_name') && !['consumer_detail'].includes(k) && b[k]).slice(0, 3).map(([k, v]) => (
                      <div key={k} style={{ fontSize: 12, color: 'var(--muted)', marginTop: 2 }}>
                        <span style={{ textTransform: 'capitalize' }}>{k.replace(/_/g, ' ')}: </span><span style={{ fontWeight: 600, color: 'var(--text)' }}>{String(v)}</span>
                      </div>
                    ))}
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 8 }}>
                    <span className={`badge badge-${b.status}`}>{STATUS_LABELS[b.status]}</span>
                    {b.total_amount && <span style={{ fontWeight: 800, color: 'var(--accent)', fontSize: 16 }}>₹{b.total_amount}</span>}
                  </div>
                </div>

                {b.notes && <div style={{ fontSize: 13, color: 'var(--muted)', marginTop: 10, paddingTop: 10, borderTop: '1px solid var(--border)' }}>Note: {b.notes}</div>}

                {next && (
                  <div style={{ marginTop: 12 }}>
                    <button className="btn btn-primary btn-sm" onClick={() => updateStatus(b.id, next.value)}>{next.label} →</button>
                  </div>
                )}
                {b.consumer && (
                  <div style={{ marginTop: next ? 8 : 12 }}>
                    <button className="btn btn-ghost btn-sm" onClick={() => navigate(`/messages?to=${b.consumer}`)}>Message Customer</button>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}