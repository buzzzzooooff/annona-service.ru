import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bell, CalendarDays, ClipboardList } from 'lucide-react';
import { api } from '../api';
import { getEmployeeMenus, type Menu } from '../api/menusApi';
import { getOrders } from '../api/ordersApi';
import { dateLabel, fullDate, isoDate } from '../components/WeeklyCalendar';
import type { Order } from '../types/orders';
import { employeeStatus, orderMoney } from './EmployeeOrdersPage';
import './AdminOverview.css';

export default function EmployeeDashboard() {
  const [data, setData] = useState<{ order?: Order; menu?: Menu; unread?: number }>();
  const today = isoDate(new Date());
  useEffect(() => {
    let current = true;
    Promise.allSettled([getOrders({ date: today }), getEmployeeMenus(), api.get<{ unread_count: number }>('/notifications/unread-count/')])
      .then(([orders, menus, notifications]) => {
        if (!current) return;
        setData({
          order: orders.status === 'fulfilled' ? orders.value[0] : undefined,
          menu: menus.status === 'fulfilled' ? menus.value.filter(({ date }) => date >= today).sort((a, b) => a.date.localeCompare(b.date))[0] : undefined,
          unread: notifications.status === 'fulfilled' ? notifications.value.data.unread_count : undefined,
        });
      });
    return () => { current = false; };
  }, [today]);
  const delivery = data?.menu?.schedule;
  const deliveryTime = delivery?.delivery_at ? new Intl.DateTimeFormat('ru-RU', {
    timeZone: delivery.timezone, hour: '2-digit', minute: '2-digit',
  }).format(new Date(delivery.delivery_at)) : undefined;
  return <section className="overview-page">
    <header className="overview-hero"><h1>{dateLabel(today, fullDate)}</h1></header>
    {!data ? <p role="status">Загрузка…</p> : <nav className="overview-metrics" aria-label="Ваши заказы и меню">
      <Link to="/orders"><ClipboardList /><span>Заказ на сегодня</span>
        <strong>{data.order ? employeeStatus[data.order.status] : 'Нет заказа'}</strong>
        {data.order && <small>№{data.order.id} · {orderMoney(data.order.total_amount)}</small>}
      </Link>
      <Link to="/menu"><CalendarDays /><span>Ближайшее меню</span>
        <strong>{data.menu ? dateLabel(data.menu.date, { day: 'numeric', month: 'long' }) : 'Пока нет'}</strong>
        {deliveryTime && <small>Доставка к {deliveryTime} по времени офиса</small>}
      </Link>
      <Link to="/notifications"><Bell /><span>Непрочитанные уведомления</span><strong>{data.unread ?? '—'}</strong></Link>
    </nav>}
  </section>;
}
