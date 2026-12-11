import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Bell, CalendarDays, ClipboardList } from 'lucide-react';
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
    <header className="overview-hero">
      <div><p className="overview-date"><CalendarDays size={16} aria-hidden="true" />{dateLabel(today, fullDate)}</p><h1>Питание в офисе</h1></div>
      <Link to="/menu">Смотреть меню <ArrowRight size={17} aria-hidden="true" /></Link>
    </header>
    {!data ? <p role="status">Загрузка…</p> : <nav className="overview-metrics" aria-label="Ваши заказы и меню">
      <Link to="/orders"><div className="overview-metric-head"><ClipboardList aria-hidden="true" /><ArrowRight aria-hidden="true" /></div><span>Заказ на сегодня</span>
        <strong>{data.order ? employeeStatus[data.order.status] : 'Нет заказа'}</strong>
        {data.order && <small>№{data.order.id} · {orderMoney(data.order.total_amount)}</small>}
      </Link>
      <Link to="/menu"><div className="overview-metric-head"><CalendarDays aria-hidden="true" /><ArrowRight aria-hidden="true" /></div><span>Ближайшее меню</span>
        <strong>{data.menu ? dateLabel(data.menu.date, { day: 'numeric', month: 'long' }) : 'Пока нет'}</strong>
        {deliveryTime && <small>Доставка к {deliveryTime} по времени офиса</small>}
      </Link>
      <Link to="/notifications"><div className="overview-metric-head"><Bell aria-hidden="true" /><ArrowRight aria-hidden="true" /></div><span>Непрочитанные уведомления</span><strong>{data.unread ?? '—'}</strong></Link>
    </nav>}
  </section>;
}
