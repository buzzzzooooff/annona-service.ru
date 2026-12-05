import { OfficeScopeProvider } from './officeScope';
import EmployeeOrdersPage from './pages/EmployeeOrdersPage';
import AdminControlPage from './pages/AdminControlPage';
import MenuPlanningPage from './pages/MenuPlanningPage';
import KitchenMenuPage from './pages/KitchenMenuPage';
import KitchenPackingPage from './pages/KitchenPackingPage';
import { Navigate, Route, Routes, useLocation } from 'react-router-dom';

import ProtectedRoute from './components/ProtectedRoute';
import AppLayout, {
  DashboardPage,
  SectionPage,
} from './components/AppLayout';

import LoginPage from './pages/LoginPage';
import EmployeeRecoveryPage from './pages/EmployeeRecoveryPage';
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
  const { search, hash } = useLocation();
  return (
    <Routes>
      <Route path="/login" element={<LoginPage key="staff" />} />
      <Route path="/employee/login" element={<LoginPage key="employee" employee />} />
      <Route path="/employee/forgot-password" element={<EmployeeRecoveryPage key="request" />} />
      <Route path="/employee/reset-password" element={<EmployeeRecoveryPage key="reset" reset />} />
      <Route path="/change-password" element={<ChangePasswordPage />} />

      <Route element={<ProtectedRoute />}>
        <Route element={<OfficeScopeProvider><AppLayout /></OfficeScopeProvider>}>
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
            <Route path="/control" element={<AdminControlPage />} />
            <Route path="/deliveries" element={<DeliveriesPage />} />
          </Route>

          {/* Разделы сотрудника */}
          <Route element={<ProtectedRoute roles={['employee']} />}>
            <Route path="/menu" element={<EmployeeMenuPage />} />
            <Route path="/orders/archive" element={<EmployeeOrdersPage archive />} />
            <Route path="/history" element={<Navigate to={{ pathname: '/orders', search, hash }} replace />} />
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
          <Route element={<ProtectedRoute roles={['manager']} />}>
            <Route path="/manager" element={<MenuPlanningPage />}>
              <Route path="menu" element={null} />
              <Route path="portions" element={null} />
            </Route>
          </Route>

          <Route element={<ProtectedRoute roles={['operator']} />}>
            <Route path="/operator/orders" element={<OrdersPage />} />
            <Route path="/operator/packing" element={<KitchenPackingPage />} />
            <Route path="/operator/deliveries" element={<DeliveriesPage />} />
            <Route path="/operator/menu" element={<KitchenMenuPage />} />
            <Route path="/operator/schedule" element={<SettingsPage />} />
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
