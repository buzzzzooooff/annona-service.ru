
import { Navigate, Outlet } from 'react-router-dom';
import { useAuth } from '../auth';
import type { UserRole } from '../types';

interface ProtectedRouteProps {
  roles?: UserRole[];
}

export default function ProtectedRoute({ roles }: ProtectedRouteProps) {
  const { user, loading } = useAuth();

  if (loading) {
    return <div className="loading-screen">Загрузка приложения...</div>;
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (roles && !roles.includes(user.role)) {
    return <Navigate to="/dashboard" replace />;
  }

  if (user.is_first_login) {
    return <Navigate to="/change-password" replace />;
  }

  return <Outlet />;
}
