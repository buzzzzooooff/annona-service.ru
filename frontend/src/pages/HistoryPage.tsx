import { useEffect, useState } from 'react';
import { getOrders } from '../api/ordersApi';
import type { Order, OrderStatus } from '../types/orders';
import './HistoryPage.css';

const statusLabels: Record<OrderStatus, string> = {
  new: 'Новый',
  accepted: 'Принят кухней',
  preparing: 'Готовится',
  packing: 'Комплектуется',
  ready: 'Готов к отправке',
  on_the_way: 'В пути',
  arrived: 'Прибыл в офис',
  cancelled: 'Отменён',
};

function getToday(): string {
  const date = new Date();
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');

  return `${year}-${month}-${day}`;
}

function formatDate(value: string): string {
  const [year, month, day] = value.split('-');
  return `${day}.${month}.${year}`;
}

function formatMoney(value: string | number): string {
  return `${Number(value).toLocaleString('ru-RU', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })} ₽`;
}

function getErrorMessage(error: unknown): string {
  const apiError = error as {
    response?: { data?: { detail?: string | string[] } };
    message?: string;
  };

  const detail = apiError.response?.data?.detail;

  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) return detail.join(' ');

  return apiError.message || 'Не удалось загрузить историю заказов.';
}

export default function HistoryPage() {
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    async function loadHistory() {
      setLoading(true);
      setError('');

      try {
        const data = await getOrders();
        const today = getToday();

        setOrders(
          data
            .filter((order) => order.order_date < today)
            .sort((a, b) => b.order_date.localeCompare(a.order_date)),
        );
      } catch (err) {
        setError(getErrorMessage(err));
      } finally {
        setLoading(false);
      }
    }

    void loadHistory();
  }, []);

  const totalAmount = orders.reduce(
    (sum, order) => sum + Number(order.total_amount),
    0,
  );

  return (
    <section className="history-page">
      <div className="history-header">
        <div>
          <span className="eyebrow">АННОНА СЕРВИС</span>
          <h1>История заказов</h1>
          <p>Все ваши заказы за прошедшие дни.</p>
        </div>

        <button
          className="history-refresh"
          onClick={() => window.location.reload()}
          disabled={loading}
        >
          ↻ Обновить
        </button>
      </div>

      {error && <div className="history-error">{error}</div>}

      <div className="history-summary">
        <div>
          <span>Завершившиеся даты</span>
          <strong>{orders.length}</strong>
        </div>

        <div>
          <span>Общая сумма</span>
          <strong>{formatMoney(totalAmount)}</strong>
        </div>
      </div>

      {loading ? (
        <div className="history-empty">Загружаем историю...</div>
      ) : orders.length === 0 ? (
        <div className="history-empty">
          <span>📋</span>
          <strong>История пока пуста</strong>
          <p>Здесь появятся ваши заказы после наступления даты их выполнения.</p>
        </div>
      ) : (
        <div className="history-list">
          {orders.map((order) => (
            <article className="history-order" key={order.id}>
              <div className="history-order-top">
                <div>
                  <span className="history-order-number">
                    ЗАКАЗ №{order.id}
                  </span>
                  <h2>{formatDate(order.order_date)}</h2>
                </div>

                <span className={`history-status status-${order.status}`}>
                  {statusLabels[order.status]}
                </span>
              </div>

              <div className="history-order-info">
                <div>
                  <span>Офис</span>
                  <strong>{order.office_name}</strong>
                </div>

                <div>
                  <span>Меню</span>
                  <strong>{order.menu_title || '—'}</strong>
                </div>

                <div>
                  <span>Позиций</span>
                  <strong>{order.items.length}</strong>
                </div>

                <div>
                  <span>Сумма</span>
                  <strong>{formatMoney(order.total_amount)}</strong>
                </div>
              </div>

              <div className="history-order-items">
                {order.items.map((item) => (
                  <div key={item.id}>
                    <span>
                      {item.product_name} × {item.quantity}
                    </span>
                    <strong>{formatMoney(item.subtotal)}</strong>
                  </div>
                ))}
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}