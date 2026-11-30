import React from 'react';

// Catches render-time errors in the page tree so a single broken view shows a
// recoverable message instead of blanking the whole app.
export default class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  componentDidCatch(error, info) {
    // eslint-disable-next-line no-console
    console.error('Unhandled UI error:', error, info);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div style={{ maxWidth: 520, margin: '80px auto', padding: 24, textAlign: 'center' }}>
          <h2 style={{ marginBottom: 8 }}>Something went wrong</h2>
          <p style={{ color: 'var(--muted)', marginBottom: 20 }}>
            The page hit an unexpected error. Please reload to continue.
          </p>
          <button
            onClick={() => window.location.reload()}
            style={{ padding: '10px 20px', border: 'none', borderRadius: 8, cursor: 'pointer', background: 'var(--accent, #F59E0B)', color: '#0D0D0F', fontWeight: 700 }}
          >
            Reload
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
