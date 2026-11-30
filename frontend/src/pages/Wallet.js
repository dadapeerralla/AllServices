import React, { useEffect, useState, useCallback } from 'react';
import api from '../api/axios';
import { useAuth } from '../context/AuthContext';
import { inr } from '../utils/format';

export default function Wallet() {
  const { user } = useAuth();
  const [balance, setBalance] = useState(0);
  const [txns, setTxns] = useState([]);
  const [loading, setLoading] = useState(true);
  const [amount, setAmount] = useState('');
  const [busy, setBusy] = useState(false);
  const [flash, setFlash] = useState('');
  const [error, setError] = useState('');

  const load = useCallback(() => {
    setLoading(true);
    setError('');
    api.get('/api/wallet/')
      .then((r) => {
        setBalance(r.data.balance);
        setTxns(r.data.transactions || []);
        setError('');
      })
      .catch(() => setError('Could not load your wallet. Please try again.'))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => { load(); }, [load]);

  const topUp = async (value) => {
    const amt = Number(value);
    if (!amt || amt <= 0) return;
    setBusy(true);
    try {
      await api.post('/api/wallet/topup/', { amount: amt });
      setFlash(`${inr(amt)} added to your wallet.`);
      setAmount('');
      load();
      setTimeout(() => setFlash(''), 3000);
    } catch (err) {
      alert(err.response?.data?.amount?.[0] || 'Top-up failed.');
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <div className="spinner">Loading wallet…</div>;

  return (
    <div className="container" style={{ paddingTop: 40, paddingBottom: 80, maxWidth: 760 }}>
      <p style={{ fontSize: 11, letterSpacing: '0.18em', textTransform: 'uppercase', color: 'var(--accent)', fontWeight: 600, marginBottom: 8 }}>{user?.first_name || user?.username}'s account</p>
      <h1 style={{ fontSize: 28, fontWeight: 800, letterSpacing: '-0.5px', marginBottom: 24 }}>Wallet</h1>

      {flash && <div style={{ background: 'rgba(16,185,129,0.1)', border: '1px solid rgba(16,185,129,0.3)', color: 'var(--success)', padding: '10px 14px', borderRadius: 'var(--radius-sm)', marginBottom: 20, fontSize: 14 }}>{flash}</div>}
      {error && <div className="error-msg" style={{ marginBottom: 20 }}>{error}</div>}

      <div className="card" style={{ background: 'linear-gradient(135deg, rgba(245,158,11,0.14), rgba(245,158,11,0.03))', borderColor: 'rgba(245,158,11,0.3)', marginBottom: 20 }}>
        <p style={{ fontSize: 11, letterSpacing: '0.14em', textTransform: 'uppercase', color: 'var(--muted)', fontWeight: 600, marginBottom: 6 }}>Available Balance</p>
        <p style={{ fontSize: 40, fontWeight: 800, color: 'var(--accent)', letterSpacing: '-2px' }}>{inr(balance)}</p>
        <p style={{ fontSize: 12, color: 'var(--muted)', marginTop: 6 }}>Use your balance at checkout on any booking.</p>
      </div>

      <div className="card" style={{ marginBottom: 20 }}>
        <h2 style={{ fontWeight: 800, fontSize: 16, marginBottom: 14 }}>Add Funds</h2>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 12 }}>
          {[100, 500, 1000, 2000].map((v) => (
            <button key={v} className="btn btn-ghost btn-sm" disabled={busy} onClick={() => topUp(v)}>+ {inr(v)}</button>
          ))}
        </div>
        <div style={{ display: 'flex', gap: 8 }}>
          <input type="number" min="1" max="10000" placeholder="Custom amount (max ₹10,000)" value={amount} onChange={(e) => setAmount(e.target.value)} />
          <button className="btn btn-primary" disabled={busy || !amount} onClick={() => topUp(amount)}>{busy ? 'Adding…' : 'Add'}</button>
        </div>
        <p style={{ fontSize: 12, color: 'var(--muted)', marginTop: 10 }}>Demo top-up — in production this is funded by a real gateway payment.</p>
      </div>

      <div className="card">
        <h2 style={{ fontWeight: 800, fontSize: 16, marginBottom: 16 }}>Transaction History</h2>
        {txns.length === 0 ? (
          <p style={{ fontSize: 13, color: 'var(--muted)' }}>No wallet activity yet.</p>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {txns.map((t) => (
              <div key={t.id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', paddingBottom: 10, borderBottom: '1px solid var(--border)' }}>
                <div>
                  <div style={{ fontWeight: 600, fontSize: 14 }}>{t.reason}</div>
                  <div style={{ fontSize: 12, color: 'var(--muted)' }}>
                    {new Date(t.created_at).toLocaleString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })}
                    {t.reference && ` · ${t.reference}`}
                  </div>
                </div>
                <span style={{ fontWeight: 800, fontSize: 15, color: t.kind === 'credit' ? 'var(--success)' : 'var(--text)' }}>
                  {t.kind === 'credit' ? '+' : '−'}{inr(t.amount)}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
