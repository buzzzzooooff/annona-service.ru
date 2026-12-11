import { useOfficeScope } from '../officeScope';
import EmployeeDashboard from '../pages/EmployeeDashboard';
import AdminOverview from '../pages/AdminOverview';
import { useEffect, useRef, useState } from 'react';
import { api } from '../api';

import {
  Navigate,
  NavLink,
  Outlet,
  useLocation,
} from 'react-router-dom';

import {
  UtensilsCrossed,
  House,
  Menu,
  X,
  ClipboardList,
  FileText,
  Bell,
  MessageSquare,
  Users,
  Building2,
  Package,
  ChartNoAxesCombined,
  Truck,
  Settings,
  LogOut,
  ChefHat,
  Store,
  CookingPot,
  UserCog,
  RefreshCw,
  CheckCircle2,
  Clock3,
  CalendarDays,
  ChevronRight,
} from 'lucide-react';

import { useAuth } from '../auth';
import { getOrders } from '../api/ordersApi';
import { getDeliveries } from '../api/deliveriesApi';
import type { Order } from '../types/orders';
import type { Delivery } from '../types/deliveries';
import type { UserRole } from '../types';

const navigation: Record<
  UserRole,
  { label: string; path: string; icon: typeof House }[]
> = {
  employee: [
    { label: 'Главная', path: '/dashboard', icon: House },
    { label: 'Оформить заказ', path: '/menu', icon: UtensilsCrossed },
    { label: 'Мои заказы', path: '/orders', icon: ClipboardList },
    { label: 'Уведомления', path: '/notifications', icon: Bell },
    { label: 'Обратная связь', path: '/feedback', icon: MessageSquare },
  ],

  operator: [
    { label: 'Главная', path: '/dashboard', icon: House },
    { label: 'Заказы', path: '/operator/orders', icon: ClipboardList },
    { label: 'Комплектация', path: '/operator/packing', icon: Package },
    { label: 'Доставка', path: '/operator/deliveries', icon: Truck },
    { label: 'Окна заказа', path: '/operator/schedule', icon: CalendarDays },
    { label: 'Обратная связь', path: '/feedback', icon: MessageSquare },
  ],

  manager: [
    { label: 'Календарь меню', path: '/manager/menu', icon: CalendarDays },
    { label: 'Сводка по порциям', path: '/manager/portions', icon: ClipboardList },
  ],

  superadmin: [
    { label: 'Главная', path: '/dashboard', icon: House },
    { label: 'Организации', path: '/organizations', icon: Building2 },
    { label: 'Офисы', path: '/offices', icon: Store },
    { label: 'Кухни', path: '/kitchens', icon: CookingPot },
    { label: 'Сотрудники', path: '/employees', icon: Users },
    { label: 'Команда кухни', path: '/operators', icon: UserCog },
    { label: 'Заказы', path: '/orders', icon: ClipboardList },
    { label: 'Каталог', path: '/catalog', icon: Package },
    {
      label: 'Отчёты',
      path: '/reports',
      icon: ChartNoAxesCombined,
    },
    { label: 'Обращения', path: '/feedback', icon: MessageSquare },
    { label: 'Контроль', path: '/control', icon: ClipboardList },
    { label: 'Лимиты', path: '/settings', icon: Settings },
  ],
};

const roleNames: Record<UserRole, string> = {
  employee: 'Сотрудник',
  operator: 'Оператор кухни',
  manager: 'Заведующий офисом',
  superadmin: 'Главный администратор',
};

export default function AppLayout() {
  const { officeId, setOfficeId, offices } = useOfficeScope();
  const { user, logout } = useAuth();
  const [unreadCount, setUnreadCount] = useState(0);
  const mobileMenu = useRef<HTMLDialogElement>(null);
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    mobileMenu.current?.close();
  }, [location.pathname]);

  useEffect(() => {
    const desktop = window.matchMedia('(min-width: 701px)');
    const closeOnDesktop = () => { if (desktop.matches) mobileMenu.current?.close(); };
    desktop.addEventListener('change', closeOnDesktop);
    return () => desktop.removeEventListener('change', closeOnDesktop);
  }, []);


  useEffect(() => {
    let mounted = true;

    const loadUnreadCount = async () => {
      if (user?.role !== 'employee') {
        if (mounted) setUnreadCount(0);
        return;
      }

      try {
        const response = await api.get<{ unread_count: number }>(
          '/notifications/unread-count/'
        );
        if (mounted) setUnreadCount(response.data.unread_count);
      } catch {
        // Ошибка счётчика не блокирует навигацию.
      }
    };

    const updateUnread = (event: Event) => setUnreadCount((event as CustomEvent<number>).detail);
    window.addEventListener('annona-unread', updateUnread);
    void loadUnreadCount();
    const intervalId = window.setInterval(() => {
      void loadUnreadCount();
    }, 10000);

    return () => {
      mounted = false;
      window.removeEventListener('annona-unread', updateUnread);
      window.clearInterval(intervalId);
    };
  }, [user?.role]);

  if (!user) return null;

  const links = navigation[user.role] ?? navigation.employee;
  const currentSection = links.find(({ path }) =>
    location.pathname === path || location.pathname.startsWith(`${path}/`),
  )?.label ?? ({
    '/deliveries': 'Доставки',
    '/catalog': 'Каталог',
    '/operator/menu': 'Управление меню',
  }[location.pathname] ?? 'Рабочее пространство');

  const fullName =
    [user.first_name, user.last_name].filter(Boolean).join(' ') ||
    user.username;

  const officeSelector = (user.role === 'operator' || user.role === 'superadmin') && (
    <label className="sidebar-office-scope">Офис
      <select aria-label="Офис рабочего пространства" value={officeId} onChange={(event) => setOfficeId(event.target.value)}>
        <option value="">Все офисы</option>
        {offices.map((office) => <option value={office.id} key={office.id}>{office.name}{office.organization_name ? ` · ${office.organization_name}` : ''}</option>)}
      </select>
    </label>
  );

  const sidebar = <>
        <div className="sidebar-brand">
          <div className="sidebar-logo">
            <img src={`${import.meta.env.BASE_URL}annona.svg`} alt="" />
          </div>

          <div>
            <strong>Аннона Сервис</strong>
            <span>Корпоративное питание</span>
          </div>
        </div>

        <div className="sidebar-section-label">МЕНЮ</div>

        {officeSelector}

        <nav className="sidebar-nav" aria-label="Основная навигация">
          {links.map(({ label, path, icon: Icon }) => (
            <NavLink
              key={path}
              to={path}
              className={({ isActive }) =>
                `nav-link ${isActive ? 'active' : ''}`
              }
              end={path === '/dashboard'}
              aria-label={label}
              title={label}
              onClick={() => mobileMenu.current?.close()}
            >
              <Icon size={18} strokeWidth={1.8} aria-hidden="true" />
              <span className="nav-label">{label}</span>
              {path === '/notifications' && unreadCount > 0 && (
                <span className="nav-notification-count" aria-label={`Непрочитанных уведомлений: ${unreadCount}`}
                >
                  {unreadCount > 99 ? '99+' : unreadCount}
                </span>
              )}
            </NavLink>
          ))}
        </nav>

        {user.role === 'operator' && user.kitchen_name && (
          <div
            className="sidebar-kitchen"
            style={{
              margin: '12px 16px',
              padding: '12px',
              borderRadius: 10,
              background: 'rgba(255,255,255,0.06)',
            }}
          >
            <div style={{ fontSize: 10, opacity: 0.65, letterSpacing: 1 }}>
              ВАША КУХНЯ
            </div>
            <div style={{ fontSize: 14, fontWeight: 600, marginTop: 4 }}>
              {user.kitchen_name}
            </div>
          </div>
        )}

        <div className="sidebar-bottom">
          <div className="user-card">
            <div className="user-avatar">
              {fullName.charAt(0).toUpperCase()}
            </div>

            <div className="user-info">
              <strong>{fullName}</strong>
              <span>{roleNames[user.role]}</span>
            </div>
          </div>

          {user.role !== 'superadmin' && <a className="sidebar-policy-link" href="/privacy-policy/" target="_blank" rel="noopener noreferrer"
            aria-label="Политика обработки персональных данных" title="Политика обработки персональных данных">
            <FileText size={17} aria-hidden="true" />
            <span>Политика обработки данных</span>
          </a>}

          <button className="logout-button" type="button" onClick={() => void logout()} aria-label="Выйти" title="Выйти">
            <LogOut size={18} />
            <span>Выйти</span>
          </button>
        </div>
  </>;

  return (
    <div className="app-shell">
      <aside className="sidebar desktop-sidebar">{sidebar}</aside>
      <dialog ref={mobileMenu} id="mobile-navigation" className="mobile-navigation" aria-label="Меню"
        onClose={() => setMenuOpen(false)}
        onClick={(event) => { if (event.target === event.currentTarget) mobileMenu.current?.close(); }}>
        {menuOpen && <div className="sidebar mobile-sidebar">
          <button type="button" className="mobile-menu-close" autoFocus aria-label="Закрыть меню"
            onClick={() => mobileMenu.current?.close()}><X size={21} aria-hidden="true" /></button>
          {sidebar}
        </div>}
      </dialog>
      <main className="main-area">
        <header className="topbar">
          <button type="button" className="mobile-menu-toggle" aria-label="Открыть меню" aria-haspopup="dialog"
            aria-expanded={menuOpen} aria-controls="mobile-navigation" onClick={() => {
              mobileMenu.current?.showModal();
              setMenuOpen(true);
            }}><Menu size={22} aria-hidden="true" /></button>
          <div className="topbar-title">
            <ChefHat size={21} />
            <span>{currentSection}</span>
          </div>
          <div className="topbar-context">
            <span>{roleNames[user.role]}</span>
            <ChevronRight size={14} aria-hidden="true" />
            <strong>{currentSection}</strong>
          </div>

          <div className="topbar-office">{officeSelector}</div>
          <div className="topbar-user" title={user.username}>Логин <strong>{user.username}</strong></div>
        </header>

        <div className="page-content">
          <Outlet />
        </div>
      </main>
    </div>
  );
}


function OperatorDashboard({ kitchenName }: { kitchenName?: string | null }) {
  const { officeId } = useOfficeScope();
  const [orders, setOrders] = useState<Order[]>([]);
  const [deliveries, setDeliveries] = useState<Delivery[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [updatedAt, setUpdatedAt] = useState<Date | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    let mounted = true;

    const loadDashboard = async () => {
      try {
        const now = new Date();
        const today = [
          now.getFullYear(),
          String(now.getMonth() + 1).padStart(2, '0'),
          String(now.getDate()).padStart(2, '0'),
        ].join('-');

        const [ordersData, deliveriesData] = await Promise.all([
          getOrders({ date: today, office_id: officeId }),
          getDeliveries({ date: today, office: officeId }),
        ]);

        if (!mounted) return;

        setOrders(ordersData);
        setDeliveries(deliveriesData);
        setError('');
        setUpdatedAt(new Date());
      } catch {
        if (mounted) {
          setError('Не удалось загрузить оперативную сводку. Попробуйте обновить данные.');
        }
      } finally {
        if (mounted) setLoading(false);
      }
    };

    void loadDashboard();

    const intervalId = window.setInterval(() => {
      void loadDashboard();
    }, 60000);

    return () => {
      mounted = false;
      window.clearInterval(intervalId);
    };
  }, [refreshKey, officeId]);

  const readyOrders = orders.filter((order) => order.status === 'ready').length;
  const activeOrders = orders.filter((order) =>
    ['new', 'accepted', 'preparing', 'packing'].includes(order.status),
  ).length;

  const activeDeliveries = deliveries.filter(
    (delivery) => !['arrived', 'cancelled'].includes(delivery.status),
  ).length;

  const delayedDeliveries = deliveries.filter(
    (delivery) => delivery.status === 'delayed' || delivery.status === 'on_the_way',
  ).length;

  const todayLabel = new Date().toLocaleDateString('ru-RU', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  });

  const statCards = [
    {
      label: 'Заказов сегодня',
      value: orders.length,
      description: 'Всего заказов на текущую дату',
      icon: ClipboardList,
    },
    {
      label: 'В обработке',
      value: activeOrders,
      description: 'Ожидают приготовления или комплектации',
      icon: Clock3,
    },
    {
      label: 'Готовы',
      value: readyOrders,
      description: 'Готовы к включению в доставку',
      icon: CheckCircle2,
    },
    {
      label: 'Активные доставки',
      value: activeDeliveries,
      description: delayedDeliveries
        ? `${delayedDeliveries} в пути или с задержкой`
        : 'Доставки, которые ещё не завершены',
      icon: Truck,
    },
  ];

  const shortcuts = [
    {
      title: 'Заказы',
      description: 'Проверить новые заказы и обновить их статусы',
      path: '/operator/orders',
      icon: ClipboardList,
    },
    {
      title: 'Комплектация',
      description: 'Контролировать приготовление и количество порций',
      path: '/operator/packing',
      icon: Package,
    },
    {
      title: 'Доставка',
      description: 'Сформировать отправку и отслеживать прибытие',
      path: '/operator/deliveries',
      icon: Truck,
    },
    {
      title: 'Окна заказа',
      description: 'Посмотреть время приёма заказов и доставки по офисам',
      path: '/operator/schedule',
      icon: CalendarDays,
    },
  ];

  const panelStyle = {
    background: 'var(--card, #ffffff)',
    border: '1px solid var(--border, #dce5f1)',
    borderRadius: 16,
    padding: 20,
    minWidth: 0,
  } as const;

  return (
    <section className="operator-overview">
      <div className="welcome-block overview-hero">
        <div>
          <p className="overview-date"><CalendarDays size={16} aria-hidden="true" />{todayLabel}</p>
          <h1>Заказы и доставки</h1>
          {kitchenName && <p>{kitchenName}</p>}
        </div>
      </div>

      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: 12,
          margin: '24px 0 14px',
        }}
      >
        <div>
          <h2 style={{ margin: 0, fontSize: 19 }}>Сводка за день</h2>
          <span style={{ color: 'var(--text-muted, #52657e)', fontSize: 12 }}>
            {updatedAt
              ? `Обновлено в ${updatedAt.toLocaleTimeString('ru-RU', {
                  hour: '2-digit',
                  minute: '2-digit',
                })} · автообновление каждую минуту`
              : 'Загрузка данных'}
          </span>
        </div>

        <button
          type="button"
          onClick={() => {
            setLoading(true);
            setRefreshKey((value) => value + 1);
          }}
          disabled={loading}
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: 8,
            border: '1px solid var(--border, #dce5f1)',
            borderRadius: 10,
            padding: '9px 13px',
            background: 'var(--card, #fff)',
            cursor: loading ? 'wait' : 'pointer',
            color: 'inherit',
          }}
        >
          <RefreshCw size={15} />
          {loading ? 'Обновление...' : 'Обновить'}
        </button>
      </div>

      {error && (
        <div
          role="alert"
          style={{
            ...panelStyle,
            marginBottom: 14,
            color: '#b54740',
            borderColor: '#e7b9b5',
          }}
        >
          {error}
        </div>
      )}

      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))',
          gap: 14,
        }}
      >
        {statCards.map(({ label, value, description, icon: Icon }) => (
          <div key={label} style={panelStyle}>
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                gap: 10,
              }}
            >
              <span style={{ color: 'var(--text-muted, #52657e)', fontSize: 13 }}>
                {label}
              </span>
              <Icon size={19} style={{ opacity: 0.65, flexShrink: 0 }} />
            </div>
            <div
              style={{
                fontSize: 34,
                lineHeight: 1.2,
                fontWeight: 700,
                margin: '12px 0 7px',
                fontVariantNumeric: 'tabular-nums',
              }}
            >
              {loading && !updatedAt ? '—' : value}
            </div>
            <div style={{ color: 'var(--text-muted, #52657e)', fontSize: 12 }}>
              {description}
            </div>
          </div>
        ))}
      </div>

      <div style={{ marginTop: 30, marginBottom: 14 }}>
        <h2 style={{ margin: 0, fontSize: 19 }}>Рабочие разделы</h2>
        <p style={{ color: 'var(--text-muted, #52657e)', margin: '6px 0 0', fontSize: 13 }}>
          Быстрый переход к основным задачам кухни
        </p>
      </div>

      <div className="dashboard-grid">
        {shortcuts.map(({ title, description, path, icon: Icon }) => (
          <NavLink to={path} key={path} className="dashboard-card">
            <div className="dashboard-card-icon">
              <Icon size={22} />
            </div>
            <h3>{title}</h3>
            <p>{description}</p>
          </NavLink>
        ))}
      </div>
    </section>
  );
}

export function DashboardPage() {
  const { user } = useAuth();

  if (!user) return null;

  if (user.role === 'superadmin') return <AdminOverview />;

  if (user.role === 'manager') return <Navigate to="/manager/menu" replace />;

  if (user.role === 'operator') {
    return <OperatorDashboard kitchenName={user.kitchen_name} />;
  }

  return <EmployeeDashboard />;
}

export function SectionPage() {
  const location = useLocation();

  const titles: Record<string, string> = {
    '/notifications': 'Уведомления',
    '/operator/orders': 'Заказы',
    '/operator/packing': 'Комплектация заказов',
    '/operator/deliveries': 'Доставка',
    '/operator/menu': 'Управление меню',
    '/catalog': 'Каталог',
    '/reports': 'Отчёты',
    '/settings': 'Лимиты',
  };

  const title = titles[location.pathname] ?? 'Раздел';

  return (
    <section>
      <div className="welcome-block">
        <span className="eyebrow">АННОНА СЕРВИС</span>

        <h1>{title}</h1>

        <p>
          Функциональность этого раздела будет подключена следующим этапом.
        </p>
      </div>
    </section>
  );
}
