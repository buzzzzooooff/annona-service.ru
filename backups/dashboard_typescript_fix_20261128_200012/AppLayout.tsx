import { useEffect, useState } from 'react';
import { api } from '../api';

import {
  NavLink,
  Outlet,
  useLocation,
  useNavigate,
} from 'react-router-dom';

import {
  UtensilsCrossed,
  LayoutDashboard,
  ClipboardList,
  History,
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
} from 'lucide-react';

import { useAuth } from '../auth';
import { getOrders } from '../api/ordersApi';
import { getDeliveries } from '../api/deliveriesApi';
import type { Order } from '../types/orders';
import type { Delivery } from '../types/deliveries';
import type { UserRole } from '../types';

const navigation: Record<
  UserRole,
  { label: string; path: string; icon: typeof LayoutDashboard }[]
> = {
  employee: [
    { label: 'Главная', path: '/dashboard', icon: LayoutDashboard },
    { label: 'Меню', path: '/menu', icon: UtensilsCrossed },
    { label: 'Мои заказы', path: '/orders', icon: ClipboardList },
    { label: 'История заказов', path: '/history', icon: History },
    { label: 'Уведомления', path: '/notifications', icon: Bell },
    { label: 'Обратная связь', path: '/feedback', icon: MessageSquare },
  ],

  operator: [
    { label: 'Главная', path: '/dashboard', icon: LayoutDashboard },
    { label: 'Заказы', path: '/operator/orders', icon: ClipboardList },
    { label: 'Комплектация', path: '/operator/packing', icon: Package },
    { label: 'Доставка', path: '/operator/deliveries', icon: Truck },
    { label: 'Меню', path: '/operator/menu', icon: UtensilsCrossed },
    { label: 'Обратная связь', path: '/feedback', icon: MessageSquare },
  ],

  superadmin: [
    { label: 'Главная', path: '/dashboard', icon: LayoutDashboard },
    { label: 'Организации', path: '/organizations', icon: Building2 },
    { label: 'Офисы', path: '/offices', icon: Store },
    { label: 'Кухни', path: '/kitchens', icon: CookingPot },
    { label: 'Сотрудники', path: '/employees', icon: Users },
    { label: 'Операторы', path: '/operators', icon: UserCog },
    { label: 'Заказы', path: '/orders', icon: ClipboardList },
    { label: 'Каталог', path: '/catalog', icon: Package },
    {
      label: 'Отчёты',
      path: '/reports',
      icon: ChartNoAxesCombined,
    },
    { label: 'Настройки', path: '/settings', icon: Settings },
  ],
};

const roleNames: Record<UserRole, string> = {
  employee: 'Сотрудник',
  operator: 'Оператор кухни',
  superadmin: 'Главный администратор',
};

export default function AppLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [unreadCount, setUnreadCount] = useState(0);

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

    void loadUnreadCount();
    const intervalId = window.setInterval(() => {
      void loadUnreadCount();
    }, 10000);

    return () => {
      mounted = false;
      window.clearInterval(intervalId);
    };
  }, [user?.role]);

  if (!user) return null;

  const links = navigation[user.role] ?? navigation.employee;

  const fullName =
    [user.first_name, user.last_name].filter(Boolean).join(' ') ||
    user.username;

  async function handleLogout() {
    await logout();
    navigate('/login', { replace: true });
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="sidebar-brand">
          <div className="sidebar-logo">
            <UtensilsCrossed size={23} />
          </div>

          <div>
            <strong>FoodOffice</strong>
            <span>Корпоративное питание</span>
          </div>
        </div>

        <div className="sidebar-section-label">МЕНЮ</div>

        <nav className="sidebar-nav">
          {links.map(({ label, path, icon: Icon }) => (
            <NavLink
              key={path}
              to={path}
              className={({ isActive }) =>
                `nav-link ${isActive ? 'active' : ''}`
              }
              end={path === '/dashboard'}
            >
              <Icon size={19} />
              <span>{label}</span>
              {path === '/notifications' && unreadCount > 0 && (
                <span
                  aria-label={`Непрочитанных уведомлений: ${unreadCount}`}
                  style={{
                    marginLeft: 'auto',
                    minWidth: 20,
                    height: 20,
                    padding: '0 6px',
                    borderRadius: 999,
                    display: 'inline-flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    background: '#c94b43',
                    color: '#fff',
                    fontSize: 12,
                    fontWeight: 700,
                  }}
                >
                  {unreadCount > 99 ? '99+' : unreadCount}
                </span>
              )}
            </NavLink>
          ))}
        </nav>

        {user.role === 'operator' && user.kitchen_name && (
          <div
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

          <button className="logout-button" onClick={handleLogout}>
            <LogOut size={18} />
            Выйти
          </button>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="topbar-title">
            <ChefHat size={21} />
            <span>Сервис корпоративного питания</span>
          </div>

          <div className="topbar-user">{fullName}</div>
        </header>

        <div className="page-content">
          <Outlet />
        </div>
      </main>
    </div>
  );
}


function OperatorDashboard({ kitchenName }: { kitchenName?: string | null }) {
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
          getOrders({ date: today }),
          getDeliveries({ date: today }),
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
  }, [refreshKey]);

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
      title: 'Меню кухни',
      description: 'Управлять блюдами и доступностью позиций',
      path: '/operator/menu',
      icon: UtensilsCrossed,
    },
  ];

  const panelStyle = {
    background: 'var(--card, #ffffff)',
    border: '1px solid var(--border, #e7e9e7)',
    borderRadius: 16,
    padding: 20,
    minWidth: 0,
  } as const;

  return (
    <section>
      <div className="welcome-block">
        <span className="eyebrow">FOODOFFICE · РАБОЧИЙ ДЕНЬ</span>
        <h1>Панель оператора кухни</h1>
        <p>Оперативная информация по заказам и доставкам на сегодня.</p>

        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            flexWrap: 'wrap',
            gap: 12,
            marginTop: 16,
          }}
        >
          {kitchenName && (
            <span style={{ fontWeight: 600 }}>{kitchenName}</span>
          )}
          <span style={{ color: 'var(--text-muted, #778078)', fontSize: 13 }}>
            <CalendarDays size={14} style={{ verticalAlign: 'middle', marginRight: 6 }} />
            {todayLabel}
          </span>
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
          <span style={{ color: 'var(--text-muted, #778078)', fontSize: 12 }}>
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
            border: '1px solid var(--border, #dfe3df)',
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
              <span style={{ color: 'var(--text-muted, #778078)', fontSize: 13 }}>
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
            <div style={{ color: 'var(--text-muted, #778078)', fontSize: 12 }}>
              {description}
            </div>
          </div>
        ))}
      </div>

      <div style={{ marginTop: 30, marginBottom: 14 }}>
        <h2 style={{ margin: 0, fontSize: 19 }}>Рабочие разделы</h2>
        <p style={{ color: 'var(--text-muted, #778078)', margin: '6px 0 0', fontSize: 13 }}>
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

  if (user.role === 'operator') {
    return <OperatorDashboard kitchenName={user.kitchen_name} />;
  }

  const roleTitles: Record<UserRole, string> = {
    employee: 'Ваше питание начинается здесь',
    operator: 'Панель оператора кухни',
    superadmin: 'Панель управления системой',
  };

  const descriptions: Record<UserRole, string> = {
    employee:
      'Выбирайте блюда, оформляйте заказы и следите за их статусом.',
    operator:
      'Работайте с заказами, меню и доставками вашей кухни.',
    superadmin:
      'Управляйте организациями, пользователями и работой сервиса.',
  };

  const cards: Record<
    UserRole,
    {
      title: string;
      description: string;
      path: string;
      icon: typeof LayoutDashboard;
    }[]
  > = {
    employee: [
      {
        title: 'Меню',
        description: 'Посмотрите доступные блюда и оформите заказ.',
        path: '/menu',
        icon: UtensilsCrossed,
      },
      {
        title: 'Мои заказы',
        description: 'Проверьте состав и текущий статус заказа.',
        path: '/orders',
        icon: ClipboardList,
      },
      {
        title: 'История заказов',
        description: 'Посмотрите свои заказы за прошедшие дни.',
        path: '/history',
        icon: History,
      },
      {
        title: 'Обратная связь',
        description: 'Задайте вопрос или отправьте предложение.',
        path: '/feedback',
        icon: MessageSquare,
      },
    ],

    operator: [
      {
        title: 'Заказы',
        description: 'Просмотр и обработка заказов.',
        path: '/operator/orders',
        icon: ClipboardList,
      },
      {
        title: 'Комплектация',
        description: 'Подготовка заказов к отправке.',
        path: '/operator/packing',
        icon: Package,
      },
      {
        title: 'Доставка',
        description: 'Работа с доставками в офисы.',
        path: '/operator/deliveries',
        icon: Truck,
      },
      {
        title: 'Меню',
        description: 'Управление меню кухни.',
        path: '/operator/menu',
        icon: UtensilsCrossed,
      },
      {
        title: 'Обратная связь',
        description: 'Просмотр обращений сотрудников.',
        path: '/feedback',
        icon: MessageSquare,
      },
    ],

    superadmin: [
      {
        title: 'Организации',
        description: 'Управление организациями сервиса.',
        path: '/organizations',
        icon: Building2,
      },
      {
        title: 'Сотрудники',
        description: 'Управление учётными записями сотрудников.',
        path: '/employees',
        icon: Users,
      },
      {
        title: 'Заказы',
        description: 'Просмотр заказов сервиса.',
        path: '/orders',
        icon: ClipboardList,
      },
      {
        title: 'Отчёты',
        description: 'Финансовая и операционная отчётность.',
        path: '/reports',
        icon: ChartNoAxesCombined,
      },
      {
        title: 'Настройки',
        description: 'Настройки приложения.',
        path: '/settings',
        icon: Settings,
      },
    ],
  };

  return (
    <section>
      <div className="welcome-block">
        <span className="eyebrow">FOODOFFICE</span>

        <h1>{roleTitles[user.role]}</h1>

        <p>{descriptions[user.role]}</p>
        {user.role === 'operator' && user.kitchen_name && (
          <div
            style={{
              marginTop: 16,
              padding: '14px 18px',
              borderRadius: 12,
              background: 'var(--surface, #f3f5f4)',
              display: 'inline-flex',
              flexDirection: 'column',
              gap: 4,
            }}
          >
            <span style={{ fontSize: 11, opacity: 0.65, letterSpacing: 1 }}>
              ВАША КУХНЯ
            </span>
            <strong>{user.kitchen_name}</strong>
          </div>
        )}
      </div>

      <div className="dashboard-grid">
        {cards[user.role].map(({ title, description, path, icon: Icon }) => (
          <NavLink
            to={path}
            key={path}
            className="dashboard-card"
          >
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
    '/settings': 'Настройки',
  };

  const title = titles[location.pathname] ?? 'Раздел';

  return (
    <section>
      <div className="welcome-block">
        <span className="eyebrow">FOODOFFICE</span>

        <h1>{title}</h1>

        <p>
          Функциональность этого раздела будет подключена следующим этапом.
        </p>
      </div>
    </section>
  );
}