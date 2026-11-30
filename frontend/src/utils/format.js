// Shared display helpers, previously duplicated across pages.

// Format a number as Indian rupees. `maxFractionDigits` lets callers keep the
// compact whole-rupee style (0) or the precise two-decimal style (2).
export const inr = (n, maxFractionDigits = 2) =>
  `₹${Number(n || 0).toLocaleString('en-IN', {
    minimumFractionDigits: 0,
    maximumFractionDigits: maxFractionDigits,
  })}`;

export const STATUS_LABELS = {
  pending: 'Pending',
  confirmed: 'Confirmed',
  in_progress: 'In Progress',
  completed: 'Completed',
  cancelled: 'Cancelled',
};

export const statusLabel = (status) => STATUS_LABELS[status] || status;
