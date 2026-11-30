import api from '../api/axios';

// Open a server-generated invoice document in a new tab via a Blob URL, cutting
// the opener link so the invoice tab cannot reach back into the app window.
function openDocument(html) {
  const url = URL.createObjectURL(new Blob([html], { type: 'text/html' }));
  const win = window.open(url, '_blank');
  if (!win) {
    URL.revokeObjectURL(url);
    window.alert('Please allow pop-ups for this site to view the invoice.');
    return false;
  }
  try {
    win.opener = null;
  } catch {
    /* cross-origin window — nothing to detach */
  }
  // Give the new tab time to load before releasing the object URL.
  setTimeout(() => URL.revokeObjectURL(url), 60000);
  return true;
}

// Fetch a payment's printable invoice and open it. Never throws — surfaces a
// friendly message instead so callers don't need their own error handling.
export async function openInvoice(paymentId) {
  try {
    const { data } = await api.get(`/api/payments/${paymentId}/invoice/`);
    return openDocument(data.html);
  } catch {
    window.alert('Could not load the invoice. Please try again.');
    return false;
  }
}

export default openInvoice;
