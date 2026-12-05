import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api';
import { getOrders } from '../api/ordersApi';
import type { Order, OrderStatus } from '../types/orders';

const transitions: { from: OrderStatus; to: OrderStatus; label: string }[] = [
  { from: 'new', to: 'accepted', label: 'Принять' },
  { from: 'accepted', to: 'preparing', label: 'В готовку' },
  { from: 'preparing', to: 'packing', label: 'В комплектацию' },
  { from: 'packing', to: 'ready', label: 'Готовы к отправке' },
];

export default function PackingOrders({ date }: { date: string }) {
  const [orders, setOrders] = useState<Order[]>([]);
  const [index, setIndex] = useState(3);
  const [selected, setSelected] = useState<number[]>([]);
  const [message, setMessage] = useState('');
  const [saving, setSaving] = useState(false);
  const transition = transitions[index];
  const eligible = orders.filter((order) => order.status === transition.from);

  useEffect(() => {
    let active = true;
    if (date) {
      getOrders({ date }).then((result) => { if (active) setOrders(result); })
        .catch(() => { if (active) setMessage('Не удалось загрузить заказы.'); });
    }
    return () => { active = false; };
  }, [date]);

  async function update() {
    setSaving(true);
    setMessage('');
    try {
      await api.post('/orders/bulk-status/', { orders: selected, status: transition.to });
      setOrders(await getOrders({ date }));
      setSelected([]);
      setMessage('Статусы выбранных заказов обновлены.');
    } catch (error) {
      const problem = error as { response?: { data?: { detail?: string } } };
      setMessage(problem.response?.data?.detail || 'Не удалось изменить статусы.');
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="kitchen-panel">
      <div className="kitchen-panel-heading"><h2>Статусы заказов</h2></div>
      <label>Перевести заказы в статус <select value={index} disabled={saving} onChange={(event) => {
        setIndex(Number(event.target.value));
        setSelected([]);
      }}>
        {transitions.map((item, position) => <option key={item.to} value={position}>{item.label}</option>)}
      </select></label>
      <p><label><input type="checkbox" disabled={saving || !eligible.length} checked={eligible.length > 0 && selected.length === eligible.length}
        onChange={(event) => setSelected(event.target.checked ? eligible.map((order) => order.id) : [])} /> Выбрать все подходящие заказы</label></p>
      {eligible.length === 0 && <p>Нет заказов для этого перехода.</p>}
      <ul className="packing-orders">
        {eligible.map((order) => (
          <li key={order.id}><label><input type="checkbox" disabled={saving} checked={selected.includes(order.id)}
            onChange={(event) => setSelected(event.target.checked
              ? [...selected, order.id] : selected.filter((id) => id !== order.id))} />
            №{order.id} · {order.employee_name} · {order.office_name}
          </label> <Link to={`/operator/orders?order=${order.id}`}>Открыть заказ</Link></li>
        ))}
      </ul>
      <button className="kitchen-button" type="button" disabled={!selected.length || saving}
        onClick={() => void update()}>Изменить статус для выбранных ({selected.length})</button>
      {message && <p role="status">{message}</p>}
    </section>
  );
}
