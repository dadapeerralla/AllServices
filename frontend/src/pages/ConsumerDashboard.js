import React, { useEffect, useState, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '../api/axios';
import { useAuth } from '../context/AuthContext';
import { SERVICES, SERVICE_LIST } from '../config/services';
import { openInvoice as openInvoiceUtil } from '../utils/invoice';
import { STATUS_LABELS } from '../utils/format';
import useEscapeKey from '../utils/useEscapeKey';

function ReviewModal({ booking, svc, onClose, onSubmit }) {
  useEscapeKey(onClose);
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      await onSubmit(svc, { booking: booking.id, rating, comment });
      onClose();
    } catch (err) {
      setError(err.response?.data?.non_field_errors?.[0]
        || err.response?.data?.booking?.[0]
        || 'Could not submit your review. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const providerField = Object.keys(booking).find((k) => k.endsWith('_name') && k !== 'consumer_name');
  const providerName = providerField ? booking[providerField] : 'Provider';

  return (
    <div style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.75)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 999, padding: 24 }}>
      <div className="card" role="dialog" aria-modal="true" style={{ width: '100%', maxWidth: 420 }}>
        <h2 style={{ fontWeight: 800, fontSize: 18, marginBottom: 20 }}>Rate {providerName}</h2>
        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label>Rating</label>
            <div style={{ display: 'flex', gap: 6 }}>
              {[1, 2, 3, 4, 5].map((n) => (
                <button key={n} type="button" onClick={() => setRating(n)}
                  style={{ width: 36, height: 36, borderRadius: 'var(--radius-sm)', fontSize: 18, cursor: 'pointer', border: '1px solid', transition: 'all 0.15s',
                    background: n <= rating ? 'rgba(245,158,11,0.15)' : 'var(--surface2)',
                    borderColor: n <= rating ? 'var(--accent)' : 'var(--border)',
                    color: n <= rating ? 'var(--accent)' : 'var(--muted)',
                  }}>★</button>
              ))}
            </div>
          </div>
          <div className="form-group">
            <label>Comment</label>
            <textarea value={comment} onChange={(e) => setComment(e.target.value)} rows={3} placeholder="Share your experience…" style={{ resize: 'vertical' }} />
          </div>
          {error && <p style={{ color: 'var(--danger)', fontSize: 13, marginBottom: 12 }}>{error}</p>}
          <div style={{ display: 'flex', gap: 8 }}>
            <button type="button" className="btn btn-ghost" onClick={onClose}>Cancel</button>
            <button type="submit" className="btn btn-primary" style={{ flex: 1, justifyContent: 'center' }} disabled={loading}>{loading ? 'Submitting…' : 'Submit Review'}</button>
          </div>
        </form>
      </div>
    </div>
  );
}

function PayModal({ booking, svc, onClose, onPaid }) {
  useEscapeKey(onClose);
  const { user } = useAuth();
  const [method, setMethod] = useState('upi');
  const [stage, setStage] = useState('form'); // form | processing | success | error
  const [error, setError] = useState('');
  const [paymentId, setPaymentId] = useState(null);
  const [balance, setBalance] = useState(0);
  const [coupon, setCoupon] = useState('');
  const [couponInfo, setCouponInfo] = useState(null);
  const [couponError, setCouponError] = useState('');
  const [useWallet, setUseWallet] = useState(false);

  const gross = Number(booking.total_amount || 0);
  const discount = couponInfo?.valid ? Number(couponInfo.discount) : 0;
  const afterDiscount = Math.max(0, gross - discount);
  const walletUsed = useWallet ? Math.min(balance, afterDiscount) : 0;
  const payable = Math.max(0, afterDiscount - walletUsed);

  useEffect(() => {
    api.get('/api/wallet/').then((r) => setBalance(Number(r.data.balance || 0))).catch(() => {});
  }, []);

  const applyCoupon = async () => {
    setCouponError('');
    if (!coupon.trim()) { setCouponInfo(null); return; }
    try {
      const { data } = await api.post('/api/wallet/coupons/validate/', { code: coupon.trim(), amount: gross });
      if (data.valid) { setCouponInfo(data); }
      else { setCouponInfo(null); setCouponError(data.message || 'Invalid coupon.'); }
    } catch {
      setCouponInfo(null);
      setCouponError('Could not validate coupon.');
    }
  };

  const loadRazorpay = () => new Promise((resolve, reject) => {
    if (window.Razorpay) return resolve();
    const existing = document.getElementById('razorpay-checkout-js');
    if (existing) {
      existing.addEventListener('load', () => resolve());
      existing.addEventListener('error', () => reject(new Error('Failed to load Razorpay checkout.')));
      return;
    }
    const script = document.createElement('script');
    script.id = 'razorpay-checkout-js';
    script.src = 'https://checkout.razorpay.com/v1/checkout.js';
    script.onload = () => resolve();
    script.onerror = () => reject(new Error('Failed to load Razorpay checkout.'));
    document.body.appendChild(script);
  });

  const handlePay = async (e) => {
    e.preventDefault();
    setStage('processing');
    setError('');
    try {
      const { data } = await api.post('/api/payments/initiate/', {
        booking_type: svc.key, booking_id: booking.id, method,
        coupon_code: couponInfo?.valid ? couponInfo.code : '',
        use_wallet: useWallet,
      });
      setPaymentId(data.payment.id);

      // Fully settled from wallet/coupon — no gateway step needed.
      if (data.payment.status === 'paid' || data.order?.mode === 'settled') {
        setStage('success');
        onPaid();
        return;
      }

      if (data.order.mode === 'mock') {
        await api.post(`/api/payments/${data.payment.id}/capture/`, { method }, {});
        setStage('success');
        onPaid();
        return;
      }

      // Razorpay hosted checkout
      await loadRazorpay();
      await new Promise((resolve, reject) => {
        const rzp = new window.Razorpay({
          key: data.checkout.key,
          amount: data.checkout.amount,
          currency: data.checkout.currency || 'INR',
          name: 'All Services',
          description: `${svc.label} booking #${booking.id}`,
          order_id: data.checkout.order_id,
          prefill: {
            name: [user?.first_name, user?.last_name].filter(Boolean).join(' ') || user?.username || '',
            email: user?.email || '',
          },
          theme: { color: '#F59E0B' },
          modal: { ondismiss: () => reject(new Error('__dismissed__')) },
          handler: async (response) => {
            try {
              await api.post(`/api/payments/${data.payment.id}/capture/`, response);
              resolve();
            } catch (err) {
              reject(err);
            }
          },
        });
        rzp.on('payment.failed', (resp) =>
          reject(new Error(resp?.error?.description || 'The payment could not be completed.')));
        rzp.open();
      });
      setStage('success');
      onPaid();
    } catch (err) {
      if (err?.message === '__dismissed__') { setStage('form'); return; }
      setError(err.response?.data?.detail || err.response?.data?.booking_id?.[0] || err.response?.data?.coupon_code?.[0] || err.message || 'Payment failed. Try again.');
      setStage('error');
    }
  };

  const openInvoice = async () => {
    await openInvoiceUtil(paymentId);
  };

  return (
    <div style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.75)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 999, padding: 24 }}>
      <div className="card" role="dialog" aria-modal="true" style={{ width: '100%', maxWidth: 420 }}>
        {stage === 'form' && (
          <>
            <h2 style={{ fontWeight: 800, fontSize: 18, marginBottom: 4 }}>Pay for Booking</h2>
            <p style={{ fontSize: 13, color: 'var(--muted)', marginBottom: 20 }}>
              {svc.label} · {booking.total_amount ? `₹${booking.total_amount}` : 'Amount on confirmation'}
            </p>
            <form onSubmit={handlePay}>
              {gross > 0 && (
                <div className="form-group">
                  <label>Coupon Code</label>
                  <div style={{ display: 'flex', gap: 8 }}>
                    <input value={coupon} onChange={(e) => { setCoupon(e.target.value.toUpperCase()); setCouponError(''); setCouponInfo(null); }} placeholder="e.g. SAVE10" />
                    <button type="button" className="btn btn-ghost" onClick={applyCoupon}>Apply</button>
                  </div>
                  {couponError && <p style={{ color: 'var(--danger)', fontSize: 12, marginTop: 4 }}>{couponError}</p>}
                  {couponInfo?.valid && <p style={{ color: 'var(--success)', fontSize: 12, marginTop: 4 }}>{couponInfo.message} (−₹{discount})</p>}
                </div>
              )}

              {gross > 0 && balance > 0 && (
                <label style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '10px 12px', border: '1px solid var(--border)', borderRadius: 'var(--radius-sm)', marginBottom: 12, cursor: 'pointer', background: useWallet ? 'rgba(16,185,129,0.08)' : 'transparent' }}>
                  <input type="checkbox" checked={useWallet} onChange={(e) => setUseWallet(e.target.checked)} style={{ width: 'auto', accentColor: 'var(--accent)' }} />
                  <span style={{ fontSize: 14 }}>Use wallet balance</span>
                  <span style={{ marginLeft: 'auto', fontSize: 13, color: 'var(--success)', fontWeight: 700 }}>₹{balance.toLocaleString('en-IN')}</span>
                </label>
              )}

              <div className="form-group">
                <label>Payment Method</label>
                {[
                  ['upi', 'UPI (GPay / PhonePe / Paytm)'],
                  ['card', 'Debit / Credit Card'],
                  ['netbanking', 'Net Banking'],
                  ['cash', 'Cash on Service'],
                ].map(([val, label]) => (
                  <label key={val} style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '10px 12px', border: '1px solid var(--border)', borderRadius: 'var(--radius-sm)', marginBottom: 8, cursor: 'pointer', background: method === val ? 'rgba(245,158,11,0.08)' : 'transparent' }}>
                    <input type="radio" name="method" value={val} checked={method === val} onChange={() => setMethod(val)} />
                    <span style={{ fontSize: 14 }}>{label}</span>
                  </label>
                ))}
              </div>

              {gross > 0 && (
                <div style={{ background: 'var(--surface2)', borderRadius: 'var(--radius-sm)', padding: '12px 14px', marginBottom: 16, fontSize: 13 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}><span style={{ color: 'var(--muted)' }}>Subtotal</span><span>₹{gross}</span></div>
                  {discount > 0 && <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--success)' }}><span>Coupon</span><span>−₹{discount}</span></div>}
                  {walletUsed > 0 && <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--success)' }}><span>Wallet</span><span>−₹{walletUsed}</span></div>}
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 800, marginTop: 6, paddingTop: 6, borderTop: '1px solid var(--border)' }}><span>Pay now</span><span>₹{payable}</span></div>
                </div>
              )}

              {error && <div style={{ color: 'var(--danger, #EF4444)', fontSize: 13, marginBottom: 12 }}>{error}</div>}
              <div style={{ display: 'flex', gap: 8 }}>
                <button type="button" className="btn btn-ghost" onClick={onClose}>Cancel</button>
                <button type="submit" className="btn btn-primary" style={{ flex: 1, justifyContent: 'center' }}>
                  {gross > 0 ? `Pay ₹${payable}` : `Pay ₹${Number(booking.total_amount || 0).toFixed(0)}`}
                </button>
              </div>
            </form>
          </>
        )}
        {stage === 'processing' && <div className="spinner">Processing payment…</div>}
        {stage === 'success' && (
          <div style={{ textAlign: 'center', padding: '20px 0' }}>
            <div style={{ width: 54, height: 54, borderRadius: 100, background: 'rgba(16,185,129,0.12)', color: 'var(--success)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 26, margin: '0 auto 16px' }}>✓</div>
            <h2 style={{ fontWeight: 800, fontSize: 19, marginBottom: 6 }}>Payment Successful</h2>
            <p style={{ fontSize: 13, color: 'var(--muted)', marginBottom: 20 }}>₹{gross > 0 ? payable : Number(booking.total_amount || 0).toFixed(0)} paid. Your provider has been notified.</p>
            <div style={{ display: 'flex', gap: 8 }}>
              <button type="button" className="btn btn-ghost" style={{ flex: 1, justifyContent: 'center' }} onClick={openInvoice}>View Invoice</button>
              <button type="button" className="btn btn-primary" style={{ flex: 1, justifyContent: 'center' }} onClick={onClose}>Done</button>
            </div>
          </div>
        )}
        {stage === 'error' && (
          <div>
            <h2 style={{ fontWeight: 800, fontSize: 18, marginBottom: 8 }}>Payment Failed</h2>
            <p style={{ fontSize: 13, color: 'var(--muted)', marginBottom: 20 }}>{error}</p>
            <div style={{ display: 'flex', gap: 8 }}>
              <button className="btn btn-ghost" onClick={onClose}>Close</button>
              <button className="btn btn-primary" onClick={() => setStage('form')}>Try Again</button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default function ConsumerDashboard() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [bookingsBySvc, setBookingsBySvc] = useState({});
  const [payments, setPayments] = useState({});
  const [loading, setLoading] = useState(true);
  const [reviewTarget, setReviewTarget] = useState(null);
  const [reviewSvc, setReviewSvc] = useState(null);
  const [payTarget, setPayTarget] = useState(null);
  const [paySvc, setPaySvc] = useState(null);
  const [success, setSuccess] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [activeTab, setActiveTab] = useState('all');

  const fetchPayments = useCallback(() => {
    api.get('/api/payments/').then((r) => {
      const map = {};
      const list = Array.isArray(r.data) ? r.data : r.data.results || [];
      list.forEach((p) => {
        if (p.booking_type) map[`${p.booking_type}:${p.booking_id}`] = p;
      });
      setPayments(map);
    }).catch(() => {});
  }, []);

  const fetchAll = useCallback(() => {
    setLoading(true);
    Promise.all(
      SERVICE_LIST.map((s) =>
        api.get(`${s.apiBase}/bookings/`).then((r) => ({ key: s.key, data: r.data })).catch(() => ({ key: s.key, data: [] }))
      )
    ).then((results) => {
      const map = {};
      results.forEach(({ key, data }) => { map[key] = Array.isArray(data) ? data : data.results || []; });
      setBookingsBySvc(map);
      fetchPayments();
    }).finally(() => setLoading(false));
  }, [fetchPayments]);

  useEffect(() => { fetchAll(); }, [fetchAll]);

  const handleCancel = async (svc, id) => {
    if (!window.confirm('Cancel this booking?')) return;
    try {
      await api.patch(`${svc.apiBase}/bookings/${id}/`, { status: 'cancelled' });
      setSuccess('Booking cancelled.');
      fetchAll();
      setTimeout(() => setSuccess(''), 3000);
    } catch (err) {
      window.alert(err.response?.data?.detail || 'Could not cancel this booking.');
    }
  };

  const handleReviewSubmit = async (svc, data) => {
    await api.post(`${svc.apiBase}/reviews/`, data);
    setSuccess('Review submitted!');
    fetchAll();
    setTimeout(() => setSuccess(''), 3000);
  };

  const allBookings = SERVICE_LIST.flatMap((s) =>
    (bookingsBySvc[s.key] || []).map((b) => ({ ...b, _svc: s }))
  ).sort((a, b) => new Date(b.created_at) - new Date(a.created_at));

  const displayedBookings = activeTab === 'all'
    ? (statusFilter === 'all' ? allBookings : allBookings.filter((b) => b.status === statusFilter))
    : (bookingsBySvc[activeTab] || []).map((b) => ({ ...b, _svc: SERVICES[activeTab] }));

  if (loading) return <div className="spinner">Loading bookings…</div>;

  return (
    <div className="container" style={{ paddingTop: 40, paddingBottom: 80 }}>
      {reviewTarget && reviewSvc && (
        <ReviewModal booking={reviewTarget} svc={reviewSvc} onClose={() => { setReviewTarget(null); setReviewSvc(null); }} onSubmit={handleReviewSubmit} />
      )}
      {payTarget && paySvc && (
        <PayModal booking={payTarget} svc={paySvc} onClose={() => { setPayTarget(null); setPaySvc(null); }} onPaid={() => { fetchPayments(); setSuccess('Payment received!'); setTimeout(() => setSuccess(''), 3000); }} />
      )}

      <p style={{ fontSize: 11, letterSpacing: '0.18em', textTransform: 'uppercase', color: 'var(--accent)', fontWeight: 600, marginBottom: 8 }}>{user?.first_name || user?.username}'s account</p>
      <h1 style={{ fontSize: 28, fontWeight: 800, letterSpacing: '-0.5px', marginBottom: 4 }}>My Bookings</h1>
      <p style={{ fontSize: 14, color: 'var(--muted)', marginBottom: 32 }}>{allBookings.length} total bookings across all services</p>

      {success && <div style={{ background: 'rgba(16,185,129,0.1)', border: '1px solid rgba(16,185,129,0.3)', color: 'var(--success)', padding: '10px 14px', borderRadius: 'var(--radius-sm)', marginBottom: 20, fontSize: 14 }}>{success}</div>}

      {/* Service Tabs */}
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 20, paddingBottom: 20, borderBottom: '1px solid var(--border)' }}>
        <button className={`btn btn-sm ${activeTab === 'all' ? 'btn-primary' : 'btn-ghost'}`} onClick={() => setActiveTab('all')}>All Services</button>
        {SERVICE_LIST.filter((s) => (bookingsBySvc[s.key] || []).length > 0).map((s) => (
          <button key={s.key} className={`btn btn-sm ${activeTab === s.key ? 'btn-primary' : 'btn-ghost'}`} onClick={() => setActiveTab(s.key)}>
            {s.icon} {s.label} ({(bookingsBySvc[s.key] || []).length})
          </button>
        ))}
      </div>

      {/* Status filter (only when all tab active) */}
      {activeTab === 'all' && (
        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 24 }}>
          {['all', 'pending', 'confirmed', 'in_progress', 'completed', 'cancelled'].map((s) => (
            <button key={s} className={`btn btn-sm ${statusFilter === s ? 'btn-primary' : 'btn-ghost'}`}
              style={{ textTransform: 'capitalize' }} onClick={() => setStatusFilter(s)}>
              {s === 'all' ? 'All Status' : STATUS_LABELS[s]}
            </button>
          ))}
        </div>
      )}

      {displayedBookings.length === 0 ? (
        <div style={{ padding: '60px 0', textAlign: 'center', color: 'var(--muted)' }}>
          <div style={{ fontSize: 40, marginBottom: 12 }}>📅</div>
          <p style={{ marginBottom: 16 }}>No bookings yet.</p>
          <button className="btn btn-primary" onClick={() => navigate('/')}>Find a Professional</button>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          {displayedBookings.map((b) => {
            const svc = b._svc;
            const providerField = Object.keys(b).find((k) => k.endsWith('_name') && k !== 'consumer_name');
            const providerName = providerField ? b[providerField] : '—';
            const providerUserId = b[svc.key.replace(/s$/, '')];
            const payment = payments[`${svc.key}:${b.id}`];
            const isPaid = payment?.status === 'paid';
            const payable = ['pending', 'confirmed', 'in_progress'].includes(b.status) && !isPaid;
            return (
              <div key={`${svc.key}-${b.id}`} className="card">
                <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap' }}>
                  <div style={{ display: 'flex', gap: 12 }}>
                    <div style={{ fontSize: 24, lineHeight: 1 }}>{svc.icon}</div>
                    <div>
                      <div style={{ fontWeight: 700, fontSize: 15 }}>{svc.label}</div>
                      <div style={{ fontSize: 13, color: 'var(--muted)', marginTop: 2 }}>with {providerName} · {b.city}</div>
                      <div style={{ fontSize: 13, color: 'var(--muted)', marginTop: 2 }}>
                        {new Date(b.scheduled_at).toLocaleString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })}
                      </div>
                    </div>
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 8 }}>
                    <span className={`badge badge-${b.status}`}>{STATUS_LABELS[b.status]}</span>
                    <span style={{ fontSize: 13, gap: 6, alignItems: 'center', display: 'flex' }}>
                      {b.total_amount && <span style={{ fontWeight: 800, color: 'var(--accent)', fontSize: 16 }}>₹{b.total_amount}</span>}
                      {payment && (
                        isPaid
                          ? <span style={{ fontSize: 11, fontWeight: 700, color: 'var(--success)', background: 'rgba(16,185,129,0.1)', padding: '2px 8px', borderRadius: 100 }}>✓ Paid</span>
                          : <span style={{ fontSize: 11, fontWeight: 700, color: 'var(--accent)', background: 'rgba(245,158,11,0.1)', padding: '2px 8px', borderRadius: 100 }}>{payment.status}</span>
                      )}
                    </span>
                  </div>
                </div>

                {b.notes && <div style={{ fontSize: 13, color: 'var(--muted)', marginTop: 10, paddingTop: 10, borderTop: '1px solid var(--border)' }}>Note: {b.notes}</div>}

                <div style={{ display: 'flex', gap: 8, marginTop: 12, flexWrap: 'wrap', alignItems: 'center' }}>
                  {b.status === 'pending' && (
                    <button className="btn btn-danger btn-sm" onClick={() => handleCancel(svc, b.id)}>Cancel</button>
                  )}
                  {providerUserId && (
                    <button className="btn btn-ghost btn-sm" onClick={() => navigate(`/messages?to=${providerUserId}`)}>Message {providerName.split(' ')[0]}</button>
                  )}
                  {b.total_amount > 0 && (
                    <>
                      {payable && (
                        <button className="btn btn-primary btn-sm" onClick={() => { setPayTarget(b); setPaySvc(svc); }}>Pay ₹{b.total_amount}</button>
                      )}
                      {isPaid && (
                        <button className="btn btn-ghost btn-sm" onClick={() => openInvoiceUtil(payment.id)}>Invoice</button>
                      )}
                    </>
                  )}
                  {b.status === 'completed' && !b.has_review && (
                    <button className="btn btn-primary btn-sm" onClick={() => { setReviewTarget(b); setReviewSvc(svc); }}>Leave Review</button>
                  )}
                  {b.status === 'completed' && b.has_review && (
                    <span style={{ fontSize: 12, color: 'var(--success)', fontWeight: 600 }}>✓ Reviewed</span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}