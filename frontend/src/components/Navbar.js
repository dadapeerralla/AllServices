import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import api from '../api/axios';
import { useAuth } from '../context/AuthContext';

function NotificationBell() {
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState([]);
  const [unread, setUnread] = useState(0);
  const ref = useRef(null);

  const refresh = () => {
    if (document.hidden) return;  // don't poll while the tab is in the background
    api.get('/api/notifications/unread-count/').then((r) => setUnread(r.data.unread)).catch(() => {});
    api.get('/api/notifications/').then((r) => setItems(Array.isArray(r.data) ? r.data.slice(0, 12) : [])).catch(() => {});
  };

  useEffect(() => { refresh(); const t = setInterval(refresh, 45000); return () => clearInterval(t); }, []);
  useEffect(() => {
    const onClick = (e) => { if (ref.current && !ref.current.contains(e.target)) setOpen(false); };
    document.addEventListener('mousedown', onClick);
    return () => document.removeEventListener('mousedown', onClick);
  }, []);

  const markAll = async () => {
    await api.post('/api/notifications/mark-all-read/');
    refresh();
  };

  return (
    <div ref={ref} style={{ position: 'relative', display: 'inline-block' }}>
      <button onClick={() => { setOpen(!open); if (!open) refresh(); }}
        style={{ position: 'relative', background: 'none', border: 'none', cursor: 'pointer', color: 'var(--muted)', fontSize: 18, padding: '8px' }}
        aria-label="Notifications">
        🔔
        {unread > 0 && (
          <span style={{ position: 'absolute', top: 0, right: 0, background: 'var(--accent)', color: '#0A0A0C', fontSize: 10, fontWeight: 800, borderRadius: 100, minWidth: 17, height: 17, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '0 4px' }}>
            {unread}
          </span>
        )}
      </button>
      {open && (
        <div style={{ position: 'absolute', right: 0, top: 44, width: 340, background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 'var(--radius)', boxShadow: '0 18px 50px rgba(0,0,0,0.55)', zIndex: 200, overflow: 'hidden' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '12px 14px', borderBottom: '1px solid var(--border)' }}>
            <span style={{ fontWeight: 800, fontSize: 14 }}>Notifications</span>
            {unread > 0 && <button className="btn btn-ghost btn-sm" onClick={markAll}>Mark all read</button>}
          </div>
          <div style={{ maxHeight: 360, overflowY: 'auto' }}>
            {items.length === 0 ? (
              <p style={{ padding: 24, textAlign: 'center', color: 'var(--muted)', fontSize: 13 }}>You're all caught up.</p>
            ) : (
              items.map((n) => (
                <div key={n.id} style={{ padding: '10px 14px', borderBottom: '1px solid var(--border)', background: n.is_read ? 'transparent' : 'rgba(245,158,11,0.05)' }}>
                  <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginBottom: 2 }}>
                    <span style={{ fontSize: 10, textTransform: 'uppercase', letterSpacing: '0.08em', color: 'var(--accent)', fontWeight: 700 }}>{n.category}</span>
                    {!n.is_read && <span style={{ width: 7, height: 7, borderRadius: 100, background: 'var(--accent)' }} />}
                  </div>
                  <div style={{ fontSize: 13, fontWeight: 600 }}>{n.title}</div>
                  {n.message && <div style={{ fontSize: 12, color: 'var(--muted)', marginTop: 2 }}>{n.message}</div>}
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function MessagesLink() {
  const [unread, setUnread] = useState(0);
  const location = useLocation();

  useEffect(() => {
    const refresh = () => {
      if (document.hidden) return;  // don't poll while the tab is in the background
      api.get('/api/messaging/unread-count/').then((r) => setUnread(r.data.unread)).catch(() => {});
    };
    refresh();
    const t = setInterval(refresh, 30000);
    return () => clearInterval(t);
  }, [location.pathname]);

  return (
    <Link to="/messages" style={{ padding: '8px 14px', fontSize: 14, color: 'var(--muted)', position: 'relative', display: 'inline-flex', alignItems: 'center', gap: 6, borderBottom: '2px solid transparent', ...(location.pathname === '/messages' ? { color: 'var(--text)', borderBottom: '2px solid var(--accent)' } : {}) }}>
      Messages
      {unread > 0 && (
        <span style={{ background: 'var(--accent)', color: '#0A0A0C', fontSize: 10, fontWeight: 800, borderRadius: 100, minWidth: 17, height: 17, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '0 4px' }}>
          {unread}
        </span>
      )}
    </Link>
  );
}

export default function Navbar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);

  // Close the mobile menu whenever the route changes.
  useEffect(() => { setMenuOpen(false); }, [location.pathname]);

  const handleLogout = () => { logout(); navigate('/'); };

  const active = (path) => location.pathname === path
    ? { color: 'var(--text)', borderBottom: '2px solid var(--accent)' }
    : {};

  return (
    <nav style={{
      position: 'sticky', top: 0, zIndex: 100,
      background: 'rgba(13,13,15,0.92)', backdropFilter: 'blur(16px)',
      borderBottom: '1px solid var(--border)',
    }}>
      <div className="container" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', height: 60 }}>
        <Link to="/" style={{ display: 'flex', alignItems: 'center', gap: 8, fontFamily: "'Space Grotesk', sans-serif", fontWeight: 800, fontSize: 18, letterSpacing: '-0.5px' }}>
          <span style={{ color: 'var(--accent)' }}>ALL</span>
          <span style={{ color: 'var(--text)' }}>SERVICES</span>
        </Link>

        <button
          className="nav-toggle"
          aria-label="Toggle navigation menu"
          aria-expanded={menuOpen}
          onClick={() => setMenuOpen((v) => !v)}
        >
          ☰
        </button>

        <div className={`nav-links${menuOpen ? ' open' : ''}`}>
          <Link to="/" style={{ padding: '8px 14px', fontSize: 14, color: 'var(--muted)', borderBottom: '2px solid transparent', transition: 'color 0.15s', ...active('/') }}>Home</Link>

          {user?.user_type === 'consumer' && (
            <>
              <Link to="/dashboard" style={{ padding: '8px 14px', fontSize: 14, color: 'var(--muted)', borderBottom: '2px solid transparent', ...active('/dashboard') }}>My Bookings</Link>
              <Link to="/favorites" style={{ padding: '8px 14px', fontSize: 14, color: 'var(--muted)', borderBottom: '2px solid transparent', ...active('/favorites') }}>Saved</Link>
              <Link to="/wallet" style={{ padding: '8px 14px', fontSize: 14, color: 'var(--muted)', borderBottom: '2px solid transparent', ...active('/wallet') }}>Wallet</Link>
              <Link to="/transactions" style={{ padding: '8px 14px', fontSize: 14, color: 'var(--muted)', borderBottom: '2px solid transparent', ...active('/transactions') }}>Transactions</Link>
            </>
          )}
          {user?.user_type === 'provider' && (
            <>
              <Link to="/jobs" style={{ padding: '8px 14px', fontSize: 14, color: 'var(--muted)', borderBottom: '2px solid transparent', ...active('/jobs') }}>My Jobs</Link>
              <Link to="/payouts" style={{ padding: '8px 14px', fontSize: 14, color: 'var(--muted)', borderBottom: '2px solid transparent', ...active('/payouts') }}>Earnings</Link>
            </>
          )}
          {user && <MessagesLink />}
          {user?.is_staff && (
            <Link to="/analytics" style={{ padding: '8px 14px', fontSize: 14, color: 'var(--muted)', borderBottom: '2px solid transparent', ...active('/analytics') }}>Analytics</Link>
          )}

          {!user ? (
            <>
              <Link to="/login" style={{ padding: '8px 14px', fontSize: 14, color: 'var(--muted)', borderBottom: '2px solid transparent', ...active('/login') }}>Login</Link>
              <Link to="/register" className="btn btn-primary btn-sm" style={{ marginLeft: 8 }}>Register</Link>
            </>
          ) : (
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginLeft: 12 }}>
              <NotificationBell />
              <Link to="/profile" style={{ padding: '4px 12px', background: 'rgba(245,158,11,0.1)', border: '1px solid rgba(245,158,11,0.25)', borderRadius: 100, fontSize: 13, color: 'var(--accent)', fontWeight: 600 }}>
                {user.first_name || user.username}
              </Link>
              <button onClick={handleLogout} className="btn btn-ghost btn-sm">Logout</button>
            </div>
          )}
        </div>
      </div>
    </nav>
  );
}