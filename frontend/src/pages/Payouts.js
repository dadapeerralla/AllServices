import React, { useEffect, useState, useCallback } from 'react';
import api from '../api/axios';
import { useAuth } from '../context/AuthContext';
import { SERVICES } from '../config/services';
import { openInvoice } from '../utils/invoice';
import { inr } from '../utils/format';
import useEscapeKey from '../utils/useEscapeKey';

const WD_STATUS = { pending: 'Pending', approved: 'Approved', rejected: 'Rejected', paid: 'Paid' };

function WithdrawModal({ balance, account, onClose, onDone }) {
  useEscapeKey(onClose);
  const [amount, setAmount] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const available = Number(balance.available_balance || 0);

  const submit = async (e) => {
    e.preventDefault();
    setError('');
    const value = Number(amount);
    if (!value || value <= 0) { setError('Enter a valid amount.'); return; }
    if (value > available) { setError(`Amount exceeds available balance of ${inr(available)}.`); return; }
    setBusy(true);
    try {
      await api.post('/api/payouts/withdrawals/', { amount: value });
      onDone();
    } catch (err) {
      const d = err.response?.data;
      setError(d?.amount?.[0] || d?.detail || d?.non_field_errors?.[0] || 'Request failed.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.75)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 999, padding: 24 }}>
      <div className="card" role="dialog" aria-modal="true" style={{ width: '100%', maxWidth: 420 }}>
        <h2 style={{ fontWeight: 800, fontSize: 18, marginBottom: 4 }}>Withdraw Funds</h2>
        <p style={{ fontSize: 13, color: 'var(--muted)', marginBottom: 20 }}>
          Available {inr(available)} → {account?.method === 'upi' ? `UPI ${account.upi_id}` : `Bank ${account?.summary || ''}`}
        </p>
        <form onSubmit={submit}>
          <div className="form-group">
            <label>Amount (₹)</label>
            <input type="number" min="1" max={available} value={amount} onChange={(e) => setAmount(e.target.value)} placeholder={`Up to ${available}`} autoFocus />
          </div>
          <div style={{ display: 'flex', gap: 8 }}>
            <button type="button" className="btn btn-ghost" onClick={onClose}>Cancel</button>
            <button type="button" className="btn btn-ghost" style={{ marginLeft: 'auto' }} onClick={() => setAmount(String(available))}>Max</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? 'Requesting…' : 'Request Payout'}</button>
          </div>
          {error && <p style={{ color: 'var(--danger)', fontSize: 13, marginTop: 12 }}>{error}</p>}
        </form>
      </div>
    </div>
  );
}

function BankForm({ account, onSaved }) {
  const [form, setForm] = useState({ method: 'upi', upi_id: '', account_holder: '', account_number: '', ifsc_code: '' });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  useEffect(() => {
    if (account) {
      setForm({
        method: account.method || 'upi', upi_id: account.upi_id || '',
        account_holder: account.account_holder || '', account_number: account.account_number || '',
        ifsc_code: account.ifsc_code || '',
      });
    }
  }, [account]);

  const set = (k, v) => setForm((p) => ({ ...p, [k]: v }));

  const save = async (e) => {
    e.preventDefault();
    setBusy(true); setError(''); setSuccess('');
    try {
      await api.put('/api/payouts/account/', form);
      setSuccess('Payout account saved.');
      onSaved();
    } catch (err) {
      const d = err.response?.data;
      setError(Object.values(d || {}).flat()[0] || 'Could not save payout account.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={save} className="card" style={{ marginBottom: 20 }}>
      <h2 style={{ fontWeight: 800, fontSize: 16, marginBottom: 4 }}>Payout Account</h2>
      <p style={{ fontSize: 13, color: 'var(--muted)', marginBottom: 20 }}>Where we send your earnings.</p>

      <div style={{ display: 'flex', gap: 8, marginBottom: 16 }}>
        {[['upi', 'UPI'], ['bank', 'Bank Transfer']].map(([val, label]) => (
          <button key={val} type="button" className={`btn btn-sm ${form.method === val ? 'btn-primary' : 'btn-ghost'}`} onClick={() => set('method', val)}>{label}</button>
        ))}
      </div>

      {form.method === 'upi' ? (
        <div className="form-group">
          <label>UPI ID</label>
          <input value={form.upi_id} onChange={(e) => set('upi_id', e.target.value)} placeholder="name@bank" />
        </div>
      ) : (
        <>
          <div className="form-group"><label>Account Holder Name</label>
            <input value={form.account_holder} onChange={(e) => set('account_holder', e.target.value)} placeholder="As per bank records" /></div>
          <div className="form-row">
            <div className="form-group"><label>Account Number</label>
              <input value={form.account_number} onChange={(e) => set('account_number', e.target.value)} /></div>
            <div className="form-group"><label>IFSC Code</label>
              <input value={form.ifsc_code} onChange={(e) => set('ifsc_code', e.target.value)} /></div>
          </div>
        </>
      )}

      {success && <p style={{ color: 'var(--success)', fontSize: 13, marginBottom: 12 }}>{success}</p>}
      {error && <p style={{ color: 'var(--danger)', fontSize: 13, marginBottom: 12 }}>{error}</p>}
      <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? 'Saving…' : 'Save Payout Account'}</button>
    </form>
  );
}

export default function Payouts() {
  const { user } = useAuth();
  const [summary, setSummary] = useState(null);
  const [account, setAccount] = useState(null);
  const [withdrawals, setWithdrawals] = useState([]);
  const [payouts, setPayouts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showWithdraw, setShowWithdraw] = useState(false);
  const [flash, setFlash] = useState('');

  const svcKey = user?.service_type ? `${user.service_type}s` : null;
  const svc = svcKey ? SERVICES[svcKey] : null;

  const fetchAll = useCallback(() => {
    setLoading(true);
    Promise.all([
      api.get('/api/payouts/summary/').then((r) => r.data).catch(() => null),
      api.get('/api/payouts/account/').then((r) => r.data).catch(() => null),
      api.get('/api/payouts/withdrawals/').then((r) => (Array.isArray(r.data) ? r.data : r.data.results || [])).catch(() => []),
      api.get('/api/payments/').then((r) => (Array.isArray(r.data) ? r.data : r.data.results || [])).catch(() => []),
    ]).then(([s, a, w, p]) => {
      setSummary(s); setAccount(a); setWithdrawals(w); setPayouts(p);
    }).finally(() => setLoading(false));
  }, []);

  useEffect(() => { fetchAll(); }, [fetchAll]);

  if (loading) return <div className="spinner">Loading earnings…</div>;

  const s = summary || {};
  const available = Number(s.available_balance || 0);
  const grossTotal = payouts.reduce((acc, p) => acc + Number(p.amount || 0), 0);
  const feeTotal = payouts.reduce((acc, p) => acc + Number(p.platform_fee || 0), 0);

  return (
    <div className="container" style={{ paddingTop: 40, paddingBottom: 80 }}>
      {showWithdraw && (
        <WithdrawModal
          balance={s} account={account}
          onClose={() => setShowWithdraw(false)}
          onDone={() => { setShowWithdraw(false); setFlash('Withdrawal requested.'); fetchAll(); setTimeout(() => setFlash(''), 3000); }}
        />
      )}

      <p style={{ fontSize: 11, letterSpacing: '0.18em', textTransform: 'uppercase', color: 'var(--accent)', fontWeight: 600, marginBottom: 8 }}>Provider Dashboard</p>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 28, flexWrap: 'wrap' }}>
        <span style={{ fontSize: 32 }}>{svc?.icon || '💰'}</span>
        <div>
          <h1 style={{ fontSize: 26, fontWeight: 800, letterSpacing: '-0.5px' }}>Earnings &amp; Payouts</h1>
          <p style={{ fontSize: 14, color: 'var(--muted)' }}>{user?.first_name || user?.username}</p>
        </div>
        <button className="btn btn-primary" style={{ marginLeft: 'auto' }} onClick={() => setShowWithdraw(true)} disabled={!account || available <= 0}>
          Withdraw
        </button>
      </div>

      {flash && <div style={{ background: 'rgba(16,185,129,0.1)', border: '1px solid rgba(16,185,129,0.3)', color: 'var(--success)', padding: '10px 14px', borderRadius: 'var(--radius-sm)', marginBottom: 20, fontSize: 14 }}>{flash}</div>}

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', gap: 12, marginBottom: 28 }}>
        {[
          ['Available Balance', inr(available), '#10B981'],
          ['Total Earned', inr(s.total_earned), 'var(--accent)'],
          ['Withdrawn', inr(s.total_withdrawn), '#3B82F6'],
          ['Pending Payout', inr(s.pending_withdrawal), '#F59E0B'],
        ].map(([label, value, color]) => (
          <div key={label} className="card" style={{ padding: 20 }}>
            <p style={{ fontSize: 11, letterSpacing: '0.1em', textTransform: 'uppercase', color: 'var(--muted)', fontWeight: 600, marginBottom: 8 }}>{label}</p>
            <p style={{ fontSize: 26, fontWeight: 800, color, letterSpacing: '-1px' }}>{value}</p>
          </div>
        ))}
      </div>

      {!account && (
        <div style={{ background: 'rgba(245,158,11,0.08)', border: '1px solid rgba(245,158,11,0.25)', color: 'var(--accent)', padding: '12px 16px', borderRadius: 'var(--radius-sm)', marginBottom: 20, fontSize: 14 }}>
          Add a payout account below to start withdrawing your earnings.
        </div>
      )}

      <BankForm account={account} onSaved={fetchAll} />

      {/* Withdrawals */}
      <div className="card" style={{ marginBottom: 24 }}>
        <h2 style={{ fontWeight: 800, fontSize: 16, marginBottom: 16 }}>Withdrawal Requests</h2>
        {withdrawals.length === 0 ? (
          <p style={{ fontSize: 13, color: 'var(--muted)' }}>No withdrawal requests yet.</p>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {withdrawals.map((w) => (
              <div key={w.id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, paddingBottom: 10, borderBottom: '1px solid var(--border)', flexWrap: 'wrap' }}>
                <div>
                  <div style={{ fontWeight: 700, fontSize: 14 }}>{inr(w.amount)}</div>
                  <div style={{ fontSize: 12, color: 'var(--muted)' }}>
                    Requested {new Date(w.requested_at).toLocaleString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })}
                    {w.reference && ` · Ref ${w.reference}`}
                  </div>
                  {w.admin_comment && <div style={{ fontSize: 12, color: 'var(--muted)' }}>Note: {w.admin_comment}</div>}
                </div>
                <span className={`badge badge-${w.status === 'paid' ? 'paid' : w.status === 'rejected' ? 'failed' : 'pending'}`}>{WD_STATUS[w.status]}</span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Earnings ledger */}
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 12, marginBottom: 16, paddingBottom: 12, borderBottom: '1px solid var(--border)' }}>
        <span style={{ fontSize: 11, letterSpacing: '0.14em', textTransform: 'uppercase', color: 'var(--accent)', fontWeight: 600 }}>Ledger</span>
        <h2 style={{ fontSize: 18, fontWeight: 800 }}>Paid Jobs</h2>
        <span style={{ fontSize: 13, color: 'var(--muted)', marginLeft: 'auto' }}>Gross {inr(grossTotal)} · Fees {inr(feeTotal)}</span>
      </div>

      {payouts.length === 0 ? (
        <div style={{ padding: '40px 0', textAlign: 'center', color: 'var(--muted)' }}>
          <p>No paid jobs yet. Payouts appear here once a customer completes payment.</p>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          {payouts.map((p) => (
            <div key={p.id} className="card">
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap' }}>
                <div>
                  <div style={{ fontWeight: 700, fontSize: 15 }}>Job #{p.booking_id} · {p.consumer_name}</div>
                  <div style={{ fontSize: 13, color: 'var(--muted)', marginTop: 2 }}>
                    {p.invoice_number} · {new Date(p.paid_at || p.created_at).toLocaleString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })}
                  </div>
                  <div style={{ fontSize: 13, color: 'var(--muted)', marginTop: 2 }}>Paid via {p.gateway}</div>
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 8 }}>
                  <span className="badge badge-paid">Paid</span>
                  <span style={{ fontWeight: 800, color: '#10B981', fontSize: 18 }}>{inr(p.provider_payout)}</span>
                </div>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 12, paddingTop: 12, borderTop: '1px solid var(--border)', flexWrap: 'wrap', gap: 8 }}>
                <span style={{ fontSize: 12, color: 'var(--muted)' }}>
                  Gross {inr(p.amount)} − platform fee {inr(p.platform_fee)}
                </span>
                <button className="btn btn-ghost btn-sm" onClick={() => openInvoice(p.id)}>View Invoice</button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
