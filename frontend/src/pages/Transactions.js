import React, { useEffect, useState, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '../api/axios';
import { useAuth } from '../context/AuthContext';
import { SERVICES } from '../config/services';
import { openInvoice } from '../utils/invoice';
import { inr } from '../utils/format';

const PAY_STATUS = { pending: 'Pending', paid: 'Paid', failed: 'Failed', refunded: 'Refunded' };
const METHOD_LABELS = { upi: 'UPI', card: 'Card', netbanking: 'Net Banking', wallet: 'Wallet', cash: 'Cash on Service' };

export default function Transactions() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [payments, setPayments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState('all');
  const [busyId, setBusyId] = useState(null);

  const fetchPayments = useCallback(() => {
    setLoading(true);
    api.get('/api/payments/')
      .then((r) => setPayments(Array.isArray(r.data) ? r.data : r.data.results || []))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => { fetchPayments(); }, [fetchPayments]);

  const refund = async (id) => {
    if (!window.confirm('Refund this payment? This cannot be undone.')) return;
    setBusyId(id);
    try {
      await api.post(`/api/payments/${id}/refund/`, {});
      fetchPayments();
    } catch (err) {
      alert(err.response?.data?.detail || 'Refund failed.');
    } finally {
      setBusyId(null);
    }
  };

  const svcOf = (p) => SERVICES[p.booking_type] || null;
  const filtered = statusFilter === 'all' ? payments : payments.filter((p) => p.status === statusFilter);
  const paidTotal = payments.filter((p) => p.status === 'paid').reduce((s, p) => s + Number(p.amount || 0), 0);
  const pendingTotal = payments.filter((p) => p.status === 'pending').reduce((s, p) => s + Number(p.amount || 0), 0);
  const feeTotal = payments.filter((p) => p.status === 'paid').reduce((s, p) => s + Number(p.platform_fee || 0), 0);

  if (loading) return <div className="spinner">Loading transactions…</div>;

  return (
    <div className="container" style={{ paddingTop: 40, paddingBottom: 80 }}>
      <p style={{ fontSize: 11, letterSpacing: '0.18em', textTransform: 'uppercase', color: 'var(--accent)', fontWeight: 600, marginBottom: 8 }}>{user?.first_name || user?.username}'s account</p>
      <h1 style={{ fontSize: 28, fontWeight: 800, letterSpacing: '-0.5px', marginBottom: 4 }}>Transactions</h1>
      <p style={{ fontSize: 14, color: 'var(--muted)', marginBottom: 32 }}>Your payment history across all services</p>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 12, marginBottom: 28 }}>
        {[
          ['Total Paid', inr(paidTotal), '#10B981'],
          ['Outstanding', inr(pendingTotal), 'var(--accent)'],
          ['Platform Fees', inr(feeTotal), 'var(--muted)'],
          ['Transactions', payments.length, 'var(--text)'],
        ].map(([label, value, color]) => (
          <div key={label} className="card" style={{ padding: 20 }}>
            <p style={{ fontSize: 11, letterSpacing: '0.1em', textTransform: 'uppercase', color: 'var(--muted)', fontWeight: 600, marginBottom: 8 }}>{label}</p>
            <p style={{ fontSize: 26, fontWeight: 800, color, letterSpacing: '-1px' }}>{value}</p>
          </div>
        ))}
      </div>

      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 20 }}>
        {['all', 'pending', 'paid', 'failed', 'refunded'].map((s) => (
          <button key={s} className={`btn btn-sm ${statusFilter === s ? 'btn-primary' : 'btn-ghost'}`}
            style={{ textTransform: 'capitalize' }} onClick={() => setStatusFilter(s)}>
            {s === 'all' ? 'All' : PAY_STATUS[s]}
          </button>
        ))}
      </div>

      {filtered.length === 0 ? (
        <div style={{ padding: '60px 0', textAlign: 'center', color: 'var(--muted)' }}>
          <div style={{ fontSize: 40, marginBottom: 12 }}>🧾</div>
          <p style={{ marginBottom: 16 }}>No transactions yet.</p>
          <button className="btn btn-primary" onClick={() => navigate('/')}>Browse Services</button>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          {filtered.map((p) => {
            const svc = svcOf(p);
            return (
              <div key={p.id} className="card">
                <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap' }}>
                  <div style={{ display: 'flex', gap: 12 }}>
                    <div style={{ fontSize: 24, lineHeight: 1 }}>{svc?.icon || '🧾'}</div>
                    <div>
                      <div style={{ fontWeight: 700, fontSize: 15 }}>{svc?.label || p.booking_type} booking #{p.booking_id}</div>
                      <div style={{ fontSize: 13, color: 'var(--muted)', marginTop: 2 }}>
                        {p.invoice_number} · {new Date(p.created_at).toLocaleString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })}
                      </div>
                      <div style={{ fontSize: 13, color: 'var(--muted)', marginTop: 2 }}>
                        {METHOD_LABELS[p.method] || p.method} · {p.gateway}
                      </div>
                    </div>
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 8 }}>
                    <span className={`badge badge-${p.status}`}>{PAY_STATUS[p.status] || p.status}</span>
                    <span style={{ fontWeight: 800, color: 'var(--accent)', fontSize: 18 }}>{inr(p.amount)}</span>
                  </div>
                </div>

                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 12, paddingTop: 12, borderTop: '1px solid var(--border)', flexWrap: 'wrap', gap: 8 }}>
                  <span style={{ fontSize: 12, color: 'var(--muted)' }}>
                    Platform fee {inr(p.platform_fee)} · Provider payout {inr(p.provider_payout)}
                    {Number(p.coupon_discount) > 0 && ` · Coupon −${inr(p.coupon_discount)}`}
                    {Number(p.wallet_used) > 0 && ` · Wallet −${inr(p.wallet_used)}`}
                  </span>
                  <div style={{ display: 'flex', gap: 8 }}>
                    {p.status === 'paid' && (
                      <button className="btn btn-ghost btn-sm" disabled={busyId === p.id} onClick={() => refund(p.id)}>
                        {busyId === p.id ? 'Refunding…' : 'Refund'}
                      </button>
                    )}
                    <button className="btn btn-ghost btn-sm" onClick={() => openInvoice(p.id)}>View Invoice</button>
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
