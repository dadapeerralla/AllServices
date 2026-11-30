import axios from 'axios';

// Same-origin by default: in dev the CRA proxy (package.json) forwards /api to
// the Django server; in production nginx proxies /api to the backend container.
// Set REACT_APP_API_URL to point at a different host when needed.
const API_URL = process.env.REACT_APP_API_URL ?? '';

const api = axios.create({ baseURL: API_URL, withCredentials: true });

const AUTH_KEYS = ['access', 'refresh'];

function clearAuth() {
  AUTH_KEYS.forEach((key) => localStorage.removeItem(key));
}

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// A single in-flight refresh shared by all waiters, so a burst of 401s triggers
// exactly one refresh call instead of one per request.
let refreshPromise = null;

function refreshAccessToken() {
  // The refresh token lives in an HttpOnly cookie; ask for a new access token
  // and let the browser attach the cookie via `withCredentials`.
  return axios
    .post(`${API_URL}/api/auth/token/refresh/`, {}, { withCredentials: true })
    .then(({ data }) => {
      localStorage.setItem('access', data.access);
      return data.access;
    });
}

api.interceptors.response.use(
  (res) => res,
  async (err) => {
    const original = err.config;
    const status = err.response?.status;
    const isTokenCall = original?.url?.includes('/api/auth/token/');

    if (status === 401 && original && !original._retry && !isTokenCall && localStorage.getItem('access')) {
      original._retry = true;
      try {
        if (!refreshPromise) {
          refreshPromise = refreshAccessToken().finally(() => {
            refreshPromise = null;
          });
        }
        const token = await refreshPromise;
        original.headers.Authorization = `Bearer ${token}`;
        return api(original);
      } catch {
        clearAuth();
        if (!window.location.pathname.startsWith('/login')) {
          window.location.href = '/login';
        }
      }
    }
    return Promise.reject(err);
  }
);

export default api;
