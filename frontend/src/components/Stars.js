import React from 'react';

// Shared star display (0–5), clamped and rounded.
export default function Stars({ rating }) {
  const n = Math.max(0, Math.min(5, Math.round(Number(rating || 0))));
  return <span className="stars">{'★'.repeat(n)}{'☆'.repeat(5 - n)}</span>;
}
