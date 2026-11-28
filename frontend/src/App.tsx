import KitchenMenuPage from './pages/KitchenMenuPage';
import KitchenPackingPage from './pages/KitchenPackingPage';
import { Navigate, Route, Routes } from 'react-router-dom';

import ProtectedRoute from './components/ProtectedRoute';
import AppLayout, {
  DashboardPage,
  SectionPage,
} from './components/AppLayout';

import LoginPage from './pages/LoginPage';
import ChangePasswordPage from './pages/ChangePasswordPage';
import AdminPage from './pages/AdminPage';
import CatalogPage from './pages/CatalogPage';
import ReportsPage from './pages/ReportsPage';
import SettingsPage from './pages/SettingsPage';
import OrdersPage from './pages/OrdersPage';
import DeliveriesPage from './pages/DeliveriesPage';
import FeedbackPage from './pages/FeedbackPage';
import EmployeeMenuPage from './pages/EmployeeMenuPage';
import NotificationsPage from './pages/NotificationsPage';

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/change-password" element={<ChangePasswordPage />} />

      <Route element={<ProtectedRoute />}>
        <Route element={<AppLayout />}>
          <Route index element={<Navigate to="/dashboard" replace />} />
          <Route path="/dashboard" element={<DashboardPage />} />

          {/* Разделы супер администратора */}
          <Route element={<ProtectedRoute roles={['superadmin']} />}>
            <Route path="/organizations" element={<AdminPage />} />
            <Route path="/offices" element={<AdminPage />} />
            <Route path="/kitchens" element={<AdminPage />} />
            <Route path="/employees" element={<AdminPage />} />
            <Route path="/operators" element={<AdminPage />} />
            <Route path="/reports" element={<ReportsPage />} />
            <Route path="/settings" element={<SettingsPage />} />
          </Route>

          {/* Разделы сотрудника */}
          <Route element={<ProtectedRoute roles={['employee']} />}>
            <Route path="/menu" element={<EmployeeMenuPage />} />
            <Route path="/history" element={<OrdersPage />} />
            <Route path="/notifications" element={<NotificationsPage />} />
          </Route>

          {/* Заказы сотрудника и супер администратора */}
          <Route
            element={
              <ProtectedRoute roles={['employee', 'superadmin']} />
            }
          >
            <Route path="/orders" element={<OrdersPage />} />
          </Route>

          {/* Рабочие разделы оператора кухни */}
          <Route element={<ProtectedRoute roles={['operator']} />}>
            <Route path="/operator/orders" element={<OrdersPage />} />
            <Route path="/operator/packing" element={<KitchenPackingPage />} />
            <Route path="/operator/deliveries" element={<DeliveriesPage />} />
            <Route path="/operator/menu" element={<KitchenMenuPage />} />
          </Route>

          {/* Обратная связь доступна всем ролям */}
          <Route
            element={
              <ProtectedRoute
                roles={['employee', 'operator', 'superadmin']}
              />
            }
          >
            <Route path="/feedback" element={<FeedbackPage />} />
          </Route>

          {/* Каталог: чтение доступно всем авторизованным ролям */}
          <Route path="/catalog" element={<CatalogPage />} />

          <Route path="*" element={<SectionPage />} />
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
}
