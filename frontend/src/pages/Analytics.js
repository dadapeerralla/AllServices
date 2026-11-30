import React, { useEffect, useMemo, useState } from 'react';
import api from '../api/axios';
import { inr as formatINR, STATUS_LABELS } from '../utils/format';

const inr = (n) => formatINR(n, 0);
const num = (n) => Number(n || 0).toLocaleString('en-IN');

const STATUS_COLORS = {
  pending: '#F59E0B', confirmed: '#3B82F6', in_progress: '#8B5CF6',
  completed: '#10B981', cancelled: '#EF4444',
};

function Kpi({ label, value, sub, color = 'var(--text)' }) {
  return (
    <div className="card" style={{ padding: 18 }}>
      <p style={{ fontSize: 11, letterSpacing: '0.08em', textTransform: 'uppercase', color: 'var(--muted)', fontWeight: 600, marginBottom: 8 }}>{label}</p>
      <p style={{ fontSize: 26, fontWeight: 800, color, letterSpacing: '-1px' }}>{value}</p>
      {sub && <p style={{ fontSize: 12, color: 'var(--muted)', marginTop: 4 }}>{sub}</p>}
    </div>
  );
}

function BarList({ items, valueKey, labelKey, color = 'var(--accent)', format = num }) {
  const max = Math.max(1, ...items.map((i) => Number(i[valueKey] || 0)));
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
      {items.map((it) => (
        <div key={it[labelKey]}>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13, marginBottom: 4 }}>
            <span>{it.icon ? `${it.icon} ` : ''}{it[labelKey]}</span>
            <span style={{ color: 'var(--muted)' }}>{format(it[valueKey])}</span>
          </div>
          <div style={{ height: 7, background: 'var(--surface2)', borderRadius: 100, overflow: 'hidden' }}>
            <div style={{ width: `${(Number(it[valueKey] || 0) / max) * 100}%`, height: '100%', background: color, borderRadius: 100 }} />
          </div>
        </div>
      ))}
    </div>
  );
}

function TrendChart({ data }) {
  const max = Math.max(1, ...data.map((d) => d.revenue));
  return (
    <div style={{ display: 'flex', alignItems: 'flex-end', gap: 14, height: 180, paddingTop: 12 }}>
      {data.length === 0 && <p style={{ color: 'var(--muted)', fontSize: 13 }}>No revenue recorded yet.</p>}
      {data.map((d) => (
        <div key={d.month} style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 6, height: '100%', justifyContent: 'flex-end' }}>
          <span style={{ fontSize: 11, color: 'var(--muted)', fontWeight: 600 }}>{inr(d.revenue)}</span>
          <div style={{ width: '100%', maxWidth: 48, height: `${(d.revenue / max) * 100}%`, minHeight: 4, background: 'linear-gradient(180deg, var(--accent), var(--accent-dim))', borderRadius: '6px 6px 0 0', transition: 'height 0.3s' }} title={`${inr(d.revenue)} · ${d.payments} payments`} />
          <span style={{ fontSize: 11, color: 'var(--muted)', whiteSpace: 'nowrap' }}>{d.month}</span>
        </div>
      ))}
    </div>
  );
}

export default function Analytics() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = () => {
    setLoading(true);
    api.get('/api/analytics/overview/')
      .then((r) => setData(r.data))
      .catch(() => setError('Could not load analytics. Staff access is required.'))
      .finally(() => setLoading(false));
  };

  useEffect(() => { load(); }, []);

  const kpis = data?.kpis || {};
  const statusItems = useMemo(
    () => (data?.bookings_by_status || []).map((s) => ({ ...s, label: STATUS_LABELS[s.status] || s.status, color: STATUS_COLORS[s.status] })),
    [data]
  );

  if (loading) return <div className="spinner">Crunching numbers…</div>;
  if (error) return <div className="container" style={{ padding: '80px 24px', textAlign: 'center', color: 'var(--muted)' }}>{error}</div>;
  if (!data) return null;

  return (
    <div className="container" style={{ paddingTop: 40, paddingBottom: 80 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', flexWrap: 'wrap', gap: 12, marginBottom: 28 }}>
        <div>
          <p style={{ fontSize: 11, letterSpacing: '0.18em', textTransform: 'uppercase', color: 'var(--accent)', fontWeight: 600, marginBottom: 8 }}>Admin</p>
          <h1 style={{ fontSize: 28, fontWeight: 800, letterSpacing: '-0.5px' }}>Platform Analytics</h1>
          <p style={{ fontSize: 13, color: 'var(--muted)', marginTop: 4 }}>
            Generated {new Date(data.generated_at).toLocaleString('en-IN')}
          </p>
        </div>
        <button className="btn btn-ghost btn-sm" onClick={load}>↻ Refresh</button>
      </div>

      {/* Top KPIs */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', gap: 12, marginBottom: 24 }}>
        <Kpi label="Gross Volume" value={inr(kpis.gross_revenue)} sub={`${num(kpis.total_payments)} payments`} color="var(--accent)" />
        <Kpi label="Platform Revenue" value={inr(kpis.platform_revenue)} sub="Commission earned" color="var(--success)" />
        <Kpi label="Provider Payouts" value={inr(kpis.provider_payouts)} sub="Owed to providers" color="#3B82F6" />
        <Kpi label="Total Bookings" value={num(kpis.total_bookings)} sub={`${num(kpis.completed_bookings)} completed`} />
        <Kpi label="Users" value={num(kpis.total_users)} sub={`${num(kpis.consumers)} consumers · ${num(kpis.providers)} providers`} />
        <Kpi label="Avg Rating" value={`★ ${kpis.avg_rating}`} sub={`${num(kpis.total_reviews)} reviews`} color="var(--accent)" />
      </div>

      {/* Secondary KPIs */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: 12, marginBottom: 28 }}>
        {[
          ['Pending Bookings', num(kpis.pending_bookings), '#F59E0B'],
          ['Cancelled', num(kpis.cancelled_bookings), 'var(--danger)'],
          ['Pending Payments', num(kpis.pending_payments), '#F59E0B'],
          ['Refunded', num(kpis.refunded_payments), '#8B5CF6'],
        ].map(([l, v, c]) => (
          <div key={l} className="card" style={{ padding: 14, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: 12, color: 'var(--muted)' }}>{l}</span>
            <span style={{ fontSize: 18, fontWeight: 800, color: c }}>{v}</span>
          </div>
        ))}
      </div>

      {/* Revenue trend + status */}
      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: 16, marginBottom: 16 }}>
        <div className="card">
          <h2 style={{ fontSize: 15, fontWeight: 800, marginBottom: 4 }}>Revenue Trend</h2>
          <p style={{ fontSize: 12, color: 'var(--muted)', marginBottom: 8 }}>Gross volume, last 6 months</p>
          <TrendChart data={data.revenue_trend} />
        </div>
        <div className="card">
          <h2 style={{ fontSize: 15, fontWeight: 800, marginBottom: 16 }}>Bookings by Status</h2>
          <BarList items={statusItems} valueKey="count" labelKey="label" color="var(--accent)" />
        </div>
      </div>

      {/* Service breakdown + top providers */}
      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: 16, marginBottom: 16 }}>
        <div className="card">
          <h2 style={{ fontSize: 15, fontWeight: 800, marginBottom: 16 }}>Revenue by Service</h2>
          <BarList
            items={data.bookings_by_service}
            valueKey="revenue"
            labelKey="label"
            color="var(--success)"
            format={inr}
          />
          <div style={{ marginTop: 20, borderTop: '1px solid var(--border)', paddingTop: 16, display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(90px, 1fr))', gap: 10 }}>
            {data.bookings_by_service.map((s) => (
              <div key={s.key}>
                <div style={{ fontSize: 11, color: 'var(--muted)' }}>{s.icon} {s.label}</div>
                <div style={{ fontWeight: 800, fontSize: 16 }}>{num(s.bookings)}</div>
                <div style={{ fontSize: 11, color: 'var(--muted)' }}>{num(s.completed)} done</div>
              </div>
            ))}
          </div>
        </div>
        <div className="card">
          <h2 style={{ fontSize: 15, fontWeight: 800, marginBottom: 16 }}>Top Providers</h2>
          {data.top_providers.length === 0 ? (
            <p style={{ fontSize: 13, color: 'var(--muted)' }}>No earnings recorded yet.</p>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              {data.top_providers.map((p, i) => (
                <div key={p.id} style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                  <span style={{ fontSize: 13, fontWeight: 800, color: 'var(--muted)', width: 18 }}>{i + 1}</span>
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ fontWeight: 700, fontSize: 14, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{p.name}</div>
                    <div style={{ fontSize: 11, color: 'var(--muted)' }}>{p.service} · {p.jobs} jobs</div>
                  </div>
                  <span style={{ fontWeight: 800, color: 'var(--success)', fontSize: 14 }}>{inr(p.earned)}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Recent payments */}
      <div className="card">
        <h2 style={{ fontSize: 15, fontWeight: 800, marginBottom: 16 }}>Recent Payments</h2>
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
            <thead>
              <tr style={{ color: 'var(--muted)', textAlign: 'left' }}>
                <th style={{ padding: '8px 10px' }}>Invoice</th>
                <th style={{ padding: '8px 10px' }}>Customer</th>
                <th style={{ padding: '8px 10px' }}>Method</th>
                <th style={{ padding: '8px 10px' }}>Status</th>
                <th style={{ padding: '8px 10px', textAlign: 'right' }}>Amount</th>
                <th style={{ padding: '8px 10px' }}>When</th>
              </tr>
            </thead>
            <tbody>
              {data.recent_payments.map((p) => (
                <tr key={p.id} style={{ borderTop: '1px solid var(--border)' }}>
                  <td style={{ padding: '8px 10px', fontFamily: 'monospace' }}>{p.invoice_number}</td>
                  <td style={{ padding: '8px 10px' }}>{p.consumer}</td>
                  <td style={{ padding: '8px 10px', color: 'var(--muted)' }}>{p.method}</td>
                  <td style={{ padding: '8px 10px' }}><span className={`badge badge-${p.status}`}>{p.status}</span></td>
                  <td style={{ padding: '8px 10px', textAlign: 'right', fontWeight: 700 }}>{inr(p.amount)}</td>
                  <td style={{ padding: '8px 10px', color: 'var(--muted)' }}>{new Date(p.created_at).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}</td>
                </tr>
              ))}
              {data.recent_payments.length === 0 && (
                <tr><td colSpan={6} style={{ padding: 20, textAlign: 'center', color: 'var(--muted)' }}>No payments yet.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
