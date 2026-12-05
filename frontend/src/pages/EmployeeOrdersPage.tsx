import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getApiErrorMessage } from '../api';
import { getOrders } from '../api/ordersApi';
import WeeklyCalendar, { dateLabel, fullDate } from '../components/WeeklyCalendar';
import { Utensils } from 'lucide-react';
import { useAuth } from '../auth';
import EmployeeOrderActions from '../components/EmployeeOrderActions';
import type { Order, OrderStatus } from '../types/orders';
import './OrdersPage.css';

export const employeeStatus: Record<OrderStatus, string> = {
  new: 'Новый', accepted: 'Принят кухней', preparing: 'Готовится', packing: 'Комплектуется',
  ready: 'Готов к отправке', on_the_way: 'В пути', arrived: 'Прибыл в офис', cancelled: 'Отменён',
};

export const orderMoney = (value: string) => new Intl.NumberFormat('ru-RU', {
  style: 'currency', currency: 'RUB',
}).format(Number(value));

export default function EmployeeOrdersPage({ archive = false }: { archive?: boolean }) {
  const { user } = useAuth();
  const today = new Intl.DateTimeFormat('sv-SE', { timeZone: user?.office_timezone ?? undefined }).format(new Date());
  const [date, setDate] = useState(archive ? '' : today);
  const [status, setStatus] = useState<OrderStatus | ''>('');
  const [search, setSearch] = useState('');
  const [orders, setOrders] = useState<Order[]>([]);
  const [expanded, setExpanded] = useState<number>();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let current = true;
    setLoading(true);
    setError('');
    getOrders({ date, status: archive ? status : '' }).then((data) => {
      if (current) setOrders(data);
    }).catch((failure) => {
      if (current) setError(getApiErrorMessage(failure, 'Не удалось загрузить заказы.'));
    }).finally(() => { if (current) setLoading(false); });
    return () => { current = false; };
  }, [archive, date, status]);

  function updateOrder(updated: Order) {
    setOrders((current) => current.map((order) => order.id === updated.id ? updated : order));
  }

  const visible = archive
    ? orders.filter((order) => (order.order_date < today || ['arrived', 'cancelled'].includes(order.status)) && String(order.id).includes(search.trim()))
    : orders;
  return <section className="orders-page">
    <header className="orders-header"><h1>{archive ? 'Архив заказов' : 'Мои заказы'}</h1>
      <Link className="orders-reset-button" to={archive ? '/orders' : '/orders/archive'}>
        {archive ? 'К заказу на дату' : 'Архив заказов'}
      </Link>
    </header>
    <WeeklyCalendar date={date || today} onChange={setDate}
      caption={(value) => value < today ? { text: 'Прошедшая дата', shortText: 'Прошло', tone: 'past' } : value === today ? 'Сегодня' : ''} />
    {archive && <div className="orders-filter-panel orders-filters">
      <label>Статус<select value={status} onChange={(event) => setStatus(event.target.value as OrderStatus | '')}>
        <option value="">Все статусы</option>
        {Object.entries(employeeStatus).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
      </select></label>
      <label>Поиск по номеру<input type="search" value={search} onChange={(event) => setSearch(event.target.value)} /></label>
      <button className="orders-reset-button" type="button" onClick={() => { setStatus(''); setDate(''); setSearch(''); }}>Все даты</button>
    </div>}
    {error && <p className="orders-alert orders-alert-error" role="alert">{error}</p>}
    {loading ? <p role="status">Загружаем заказы…</p> : !error && !visible.length
      ? <div className="orders-filter-panel"><strong>{archive ? 'Заказы не найдены' : 'На эту дату заказа нет'}</strong>
        {!archive && date >= today && <p><Link className="privacy-link" to="/menu">Перейти к оформлению заказа</Link></p>}
      </div>
      : !loading && visible.map((order) => <article className="orders-filter-panel employee-order-card" key={order.id}>
        <header className="employee-order-header">
          <div>
            <p>{dateLabel(order.order_date, fullDate)}</p>
            <h2>Заказ №{order.id}</h2>
          </div>
          <span className="employee-order-status" data-status={order.status}>{employeeStatus[order.status]}</span>
        </header>
        {archive && <button className="orders-reset-button" type="button" aria-expanded={expanded === order.id}
          onClick={() => setExpanded(expanded === order.id ? undefined : order.id)}>{expanded === order.id ? 'Свернуть' : 'Состав заказа'}</button>}
        {(!archive || expanded === order.id) && <ul className="employee-order-lines">
          {order.items.map((item) => <li key={item.id}>
            <div className="employee-order-dish-image">
              {item.photo ? <img src={item.photo} alt="" loading="lazy" /> : <Utensils size={19} aria-hidden="true" />}
            </div>
            <div className="employee-order-dish">
              <strong>{item.product_name}</strong>
              <div><span>{item.quantity} шт.</span>
                {item.is_halal && <span className="employee-order-halal">Халяль</span>}
                {item.is_unavailable && <span>Исключено из заказа</span>}
              </div>
            </div>
            {!item.is_unavailable && <strong>{orderMoney(item.subtotal)}</strong>}
          </li>)}
        </ul>}
        <div className="employee-order-total"><span>Итого</span><strong>{orderMoney(order.total_amount)}</strong></div>
        {!archive && <EmployeeOrderActions order={order} onChange={updateOrder} />}
        {archive && expanded === order.id && order.comment && <div className="employee-order-comment">
          <strong>Комментарий к заказу</strong><p>{order.comment}</p>
        </div>}
      </article>)}
  </section>;
}
