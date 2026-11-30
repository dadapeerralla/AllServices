import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

export default function ProtectedRoute({ children, userType, adminOnly }) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) return <div className="spinner">Loading…</div>;
  if (!user) return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  if (adminOnly && !user.is_staff) return <Navigate to="/" replace />;
  if (userType && user.user_type !== userType) return <Navigate to="/" replace />;

  return children;
}
