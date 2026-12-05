import { useOfficeScope } from '../officeScope';
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import InlineConfirmation from '../components/InlineConfirmation';
import { api, getApiErrorMessage } from '../api';
import WeeklyCalendar, { isoDate } from '../components/WeeklyCalendar';
import { getOrders } from '../api/ordersApi';
import type { Order } from '../types/orders';
import './KitchenPages.css';

export default function KitchenPackingPage() {
  const { officeId } = useOfficeScope();
  const [date, setDate] = useState(isoDate(new Date()));
  const [data, setData] = useState<Order[]>();
  const [packed, setPacked] = useState<Record<string, boolean>>({});
  const [confirm, setConfirm] = useState(false);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  useEffect(() => {
    let current = true;
    setPacked({});
    setConfirm(false);
    setNotice('');
    setData(undefined);
    setError('');
    getOrders({ date, status: 'packing', office_id: officeId }).then((result) => { if (current) setData(result); })
      .catch((failure) => { if (current) setError(getApiErrorMessage(failure, 'Не удалось загрузить комплектацию.')); });
    return () => { current = false; };
  }, [date, officeId]);
  async function markReady() {
    if (!data?.length) return;
    setSaving(true);
    setError('');
    try {
      await api.post('/orders/bulk-status/', { orders: data.map(({ id }) => id), status: 'ready' });
      setData([]);
      setNotice('Заказы готовы к отправке.');
      setConfirm(false);
    } catch (failure) {
      setError(getApiErrorMessage(failure, 'Не удалось изменить статусы заказов.'));
    } finally { setSaving(false); }
  }
  const grouped = new Map<string, { name: string; office: string; quantity: number }>();
  for (const order of data ?? []) {
    for (const item of order.items.filter((item) => !item.is_unavailable)) {
      const key = `${order.office}/${item.product_name}`;
      const row = grouped.get(key) ?? { name: item.product_name, office: order.office_name, quantity: 0 };
      row.quantity += item.quantity;
      grouped.set(key, row);
    }
  }
  const items = [...grouped.entries()];

  return (
    <section className="kitchen-page">
      <header className="kitchen-page-header"><div><h1>Комплектация</h1><p>Блюда, которые нужно разложить по заказам.</p></div></header>
      <WeeklyCalendar date={date} onChange={setDate} disabled={saving} caption={() => ' '} />
      {error && <p role="alert" className="kitchen-alert kitchen-alert-error">{error}</p>}
      {notice && <p role="status">{notice}</p>}
      {!data && !error && <p>Загружаем заказы…</p>}
      {data && <section className="kitchen-panel" style={{ marginTop: 16 }}>
        <div className="packing-toolbar"><h2>Порции к комплектации</h2>
        {data.length > 0 && !confirm && <button className="primary-button" type="button" onClick={() => setConfirm(true)}>
          Все заказы готовы к отправке
        </button>}
        </div>
        {confirm && <InlineConfirmation message={`Заказов к отправке: ${data.length}.`} action="Отметить готовыми"
          confirm={() => void markReady()} cancel={() => setConfirm(false)} busy={saving} />}
        {!items.length && <p>На эту дату нет заказов в статусе «Комплектуется».</p>}
        <div className="packing-checklist">
          {items.map(([key, item]) => <label key={key} className="packing-checklist-row">
            <input type="checkbox" checked={Boolean(packed[`${key}/${item.quantity}`])}
              onChange={(event) => setPacked({ ...packed, [`${key}/${item.quantity}`]: event.target.checked })} />
            <span><strong>{item.name}</strong><small>{item.office}</small></span>
            <strong>{item.quantity} порц.</strong>
          </label>)}
        </div>
        <Link className="privacy-link" to={`/operator/orders?date=${date}`}>Открыть заказы</Link>
      </section>}
    </section>
  );
}
