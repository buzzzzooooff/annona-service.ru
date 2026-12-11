import { useOfficeScope } from '../officeScope';
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api';
import { getKitchens, getOffices, getOrganizations } from '../api/adminApi';
import { getDeliveries } from '../api/deliveriesApi';
import { getOrders } from '../api/ordersApi';
import { getScheduleExceptions, getWeeklySchedules } from '../api/settingsApi';
import type { Kitchen, Office, Organization } from '../types/admin';
import type { Delivery } from '../types/deliveries';
import type { Order } from '../types/orders';
import type { ScheduleException, WeeklySchedule } from '../types/settings';
import { ArrowRight, Building2, CalendarDays, ClipboardList, CookingPot, Store, Truck, Wallet } from 'lucide-react';
import './AdminOverview.css';

type Overview = {
  offices: Office[];
  kitchens: Kitchen[];
  organizations: Organization[];
  weekly: WeeklySchedule[];
  exceptions: ScheduleException[];
  orders: Order[];
  deliveries: Delivery[];
  menus: {
    kitchen: number | null;
    office: number | null;
    is_published: boolean;
    items: { organization_id: number }[];
  }[];
};

const money = new Intl.NumberFormat('ru-RU', { style: 'currency', currency: 'RUB' });

export default function AdminOverview() {
  const { officeId } = useOfficeScope();
  const [data, setData] = useState<Overview>();
  const [error, setError] = useState('');
  const now = new Date();
  const today = new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  const weekday = (now.getDay() + 6) % 7;

  useEffect(() => {
    let active = true;
    Promise.all([
      getOffices(), getKitchens(), getOrganizations(),
      getWeeklySchedules(), getScheduleExceptions(),
      getOrders({ date: today }), getDeliveries({ date: today }),
      api.get<Overview['menus']>('/menus/', { params: { date: today } }),
    ]).then(([offices, kitchens, organizations, weekly, exceptions, orders, deliveries, menus]) => {
      if (active) setData({ offices, kitchens, organizations, weekly, exceptions, orders, deliveries, menus: menus.data });
    }).catch(() => { if (active) setError('Не удалось загрузить данные главного экрана.'); });
    return () => { active = false; };
  }, [today]);

  const activeOrganizations = data?.organizations.filter((organization) => organization.is_active) ?? [];
  const offices = data?.offices.filter((office) =>
    office.is_active && (!officeId || String(office.id) === officeId) && activeOrganizations.some((organization) => organization.id === office.organization)) ?? [];
  const kitchens = data?.kitchens.filter((kitchen) => kitchen.is_active) ?? [];
  const officeSchedules = offices.map((office) => ({
    office,
    schedule: data?.exceptions.find((day) => day.office === office.id && day.date === today) ??
      data?.weekly.find((day) => day.office === office.id && day.weekday === weekday),
  }));
  const orders = data?.orders.filter((row) => !officeId || String(row.office) === officeId) ?? [];
  const deliveries = data?.deliveries.filter((row) => !officeId || String(row.office) === officeId) ?? [];
  const delayed = deliveries.filter((delivery) => delivery.status === 'delayed');
  const officeRows = officeSchedules.map(({ office, schedule }) => ({
    office,
    orderWindow: !schedule ? 'Не настроен' : !schedule.is_working_day ? 'Нерабочий день'
      : schedule.order_open_time && schedule.order_close_time
        ? `${schedule.order_open_time.slice(0, 5)}–${schedule.order_close_time.slice(0, 5)}` : 'Не настроен',
    hasMenu: data?.menus.some((menu) => menu.is_published && menu.kitchen === office.kitchen &&
      (menu.office === null || menu.office === office.id) &&
      menu.items.some((item) => item.organization_id === office.organization)),
    orders: orders.filter((order) => order.office === office.id && order.status !== 'cancelled').length,
    deliveries: deliveries.filter((delivery) => delivery.office === office.id && delivery.status !== 'cancelled').length,
  }));

  return (
    <section className="overview-page">
      <header className="overview-hero">
        <div>
          <p className="overview-date"><CalendarDays size={16} aria-hidden="true" />{now.toLocaleDateString('ru-RU', { dateStyle: 'full' })}</p>
          <h1>Сводка на сегодня</h1>
        </div>
        <Link to="/reports">Открыть отчёты <ArrowRight size={17} aria-hidden="true" /></Link>
      </header>
      {error && <p className="settings-error" role="alert">{error}</p>}
      {!data && !error && <p role="status">Загружаем сводку…</p>}
      {data && <>
        <nav className="overview-metrics" aria-label="Заказы и доставки сегодня">
          <Link to="/orders"><div className="overview-metric-head"><ClipboardList aria-hidden="true" /><ArrowRight aria-hidden="true" /></div><span>Заказы сегодня</span><strong>{orders.length}</strong><small>Новых: {orders.filter(({ status }) => status === 'new').length}</small></Link>
          <Link to="/reports"><div className="overview-metric-head"><Wallet aria-hidden="true" /><ArrowRight aria-hidden="true" /></div><span>Сумма заказов</span><strong>{money.format(orders.filter(({ status }) => status !== 'cancelled').reduce((total, order) => total + Number(order.total_amount), 0))}</strong><small>За сегодня без отменённых</small></Link>
          <Link to="/deliveries"><div className="overview-metric-head"><Truck aria-hidden="true" /><ArrowRight aria-hidden="true" /></div><span>Доставки сегодня</span><strong>{deliveries.length}</strong><small>Задержаны: {delayed.length}</small></Link>
        </nav>

        <div className="overview-columns">
          <section className="overview-panel">
            <h2>Питание по офисам</h2>
            {officeRows.length ? (
              <>
                <div className="overview-table-wrap">
                  <table className="overview-table">
                    <thead><tr><th>Офис</th><th>Приём заказов</th><th>Меню</th><th>Заказы</th><th>Доставки</th></tr></thead>
                    <tbody>{officeRows.map(({ office, orderWindow, hasMenu, orders, deliveries }) => (
                      <tr key={office.id}>
                        <th scope="row">{office.name}</th>
                        <td>{orderWindow}</td>
                        <td><span className={hasMenu ? 'overview-menu-status available' : 'overview-menu-status'}>{hasMenu ? 'Опубликовано' : 'Нет меню'}</span></td>
                        <td>{orders}</td><td>{deliveries}</td>
                      </tr>
                    ))}</tbody>
                  </table>
                </div>
                <ul className="overview-offices">
                  {officeRows.map(({ office, orderWindow, hasMenu, orders, deliveries }) => (
                    <li key={office.id}>
                      <div className="overview-office-heading">
                        <strong>{office.name}</strong>
                        <span className={hasMenu ? 'overview-menu-status available' : 'overview-menu-status'}>{hasMenu ? 'Опубликовано' : 'Нет меню'}</span>
                      </div>
                      <dl>
                        <div><dt>Приём заказов</dt><dd>{orderWindow}</dd></div>
                        <div><dt>Заказы</dt><dd>{orders}</dd></div>
                        <div><dt>Доставки</dt><dd>{deliveries}</dd></div>
                      </dl>
                    </li>
                  ))}
                </ul>
              </>
            ) : <p>Активных офисов пока нет.</p>}
          </section>

          <section className="overview-panel">
            <h2>Структура сервиса</h2>
            <Link to="/organizations" className="overview-row"><Building2 size={18} /><strong>Организации</strong><span>{activeOrganizations.length}</span></Link>
            <Link to="/offices" className="overview-row"><Store size={18} /><strong>Офисы</strong><span>{offices.length}</span></Link>
            <Link to="/kitchens" className="overview-row"><CookingPot size={18} /><strong>Кухни</strong><span>{kitchens.length}</span></Link>
            <Link to="/catalog" className="overview-catalog">Открыть каталог и цены офисов <ArrowRight size={16} aria-hidden="true" /></Link>
          </section>
        </div>
      </>}
    </section>
  );
}
