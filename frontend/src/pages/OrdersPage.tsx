import { useEffect, useMemo, useRef, useState } from 'react';
import { useAuth } from '../auth';
import {
  cancelOrder,
  changeOrderStatus,
  getOrder,
  getOrders,
} from '../api/ordersApi';
import type {
  Order,
  OrderStatus,
} from '../types/orders';
import './OrdersPage.css';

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

const statusClasses: Record<OrderStatus, string> = {
  new: 'status-new',
  accepted: 'status-accepted',
  preparing: 'status-preparing',
  packing: 'status-packing',
  ready: 'status-ready',
  on_the_way: 'status-on-the-way',
  arrived: 'status-arrived',
  cancelled: 'status-cancelled',
};

const nextStatuses: Partial<Record<OrderStatus, OrderStatus>> = {
  new: 'accepted',
  accepted: 'preparing',
  preparing: 'packing',
  packing: 'ready',
  ready: 'on_the_way',
  on_the_way: 'arrived',
};

function formatDate(value: string): string {
  if (!value) return '—';

  const [year, month, day] = value.split('-');
  return `${day}.${month}.${year}`;
}

function formatDateTime(value: string): string {
  if (!value) return '—';

  return new Date(value).toLocaleString('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function formatMoney(value: string | number): string {
  return `${Number(value).toLocaleString('ru-RU', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })} ₽`;
}

function getErrorMessage(error: unknown): string {
  const apiError = error as {
    response?: {
      data?: {
        detail?: string;
        status?: string;
        items?: string | string[];
      };
    };
    message?: string;
  };

  const data = apiError.response?.data;

  if (data?.detail) return data.detail;
  if (data?.status) return data.status;

  if (data?.items) {
    return Array.isArray(data.items)
      ? data.items.join(' ')
      : data.items;
  }

  return apiError.message || 'Произошла ошибка. Попробуйте ещё раз.';
}

export default function OrdersPage() {
  const { user } = useAuth();

  const [orders, setOrders] = useState<Order[]>([]);
  const [selectedOrder, setSelectedOrder] = useState<Order | null>(null);

  const [dateFilter, setDateFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [officeFilter, setOfficeFilter] = useState('');

  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [detailsLoading, setDetailsLoading] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [statusComment, setStatusComment] = useState('');
  const detailsRequestId = useRef(0);

  const isEmployee = user?.role === 'employee';
  const canManage = user?.role === 'operator' || user?.role === 'superadmin';

  const pageTitle = isEmployee ? 'Мои заказы' : 'Заказы';

  async function loadOrders() {
    setLoading(true);
    setError('');

    try {
      const data = await getOrders({
        date: dateFilter,
        status: statusFilter as OrderStatus | '',
        office_id: officeFilter,
      });

      setOrders(data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadOrders();
    // Загрузка списка при изменении фильтров.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dateFilter, statusFilter, officeFilter]);

  const filteredOrders = useMemo(() => {
    const normalizedSearch = search.trim().toLowerCase();

    if (!normalizedSearch) return orders;

    return orders.filter((order) => {
      return (
        String(order.id).includes(normalizedSearch) ||
        order.employee_name.toLowerCase().includes(normalizedSearch) ||
        order.organization_name.toLowerCase().includes(normalizedSearch) ||
        order.office_name.toLowerCase().includes(normalizedSearch)
      );
    });
  }, [orders, search]);

  async function openOrder(orderId: number) {
    const requestId = ++detailsRequestId.current;
    setDetailsLoading(true);
    setSelectedOrder(null);
    setStatusComment('');
    setError('');
    setSuccess('');

    try {
      const order = await getOrder(orderId);
      if (requestId === detailsRequestId.current) {
        setSelectedOrder(order);
      }
    } catch (err) {
      if (requestId === detailsRequestId.current) {
        setError(getErrorMessage(err));
      }
    } finally {
      if (requestId === detailsRequestId.current) {
        setDetailsLoading(false);
      }
    }
  }

  async function handleStatusChange() {
    if (!selectedOrder || !nextStatuses[selectedOrder.status]) return;

    const nextStatus = nextStatuses[selectedOrder.status];

    if (!nextStatus) return;

    setActionLoading(true);
    setError('');
    setSuccess('');

    try {
      await changeOrderStatus(selectedOrder.id, {
        status: nextStatus,
        comment: statusComment,
      });

      setSuccess(`Статус заказа №${selectedOrder.id} изменён.`);
      setStatusComment('');

      await loadOrders();
      const updatedOrder = await getOrder(selectedOrder.id);
      setSelectedOrder(updatedOrder);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setActionLoading(false);
    }
  }

  async function handleCancelOrder() {
    if (!selectedOrder) return;

    const confirmed = window.confirm(
      `Вы действительно хотите отменить заказ №${selectedOrder.id}?`,
    );

    if (!confirmed) return;

    setActionLoading(true);
    setError('');
    setSuccess('');

    try {
      await cancelOrder(selectedOrder.id);

      setSuccess(`Заказ №${selectedOrder.id} отменён.`);
      setSelectedOrder(null);
      await loadOrders();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setActionLoading(false);
    }
  }

  const canCancelSelectedOrder =
    isEmployee &&
    selectedOrder?.employee === user?.id &&
    selectedOrder?.status === 'new';

  const nextStatus = selectedOrder
    ? nextStatuses[selectedOrder.status]
    : undefined;

  const totalAmount = filteredOrders.reduce(
    (sum, order) => sum + Number(order.total_amount),
    0,
  );

  return (
    <section className="orders-page">
      <div className="orders-header">
        <div>
          <span className="orders-eyebrow">FOODOFFICE</span>
          <h1>{pageTitle}</h1>
          <p>
            {isEmployee
              ? 'Просматривайте свои заказы и следите за их статусом.'
              : 'Просматривайте заказы и управляйте их обработкой.'}
          </p>
        </div>

        <button
          className="orders-refresh-button"
          onClick={() => void loadOrders()}
          disabled={loading}
        >
          ↻ Обновить
        </button>
      </div>

      {error && (
        <div className="orders-alert orders-alert-error">
          {error}
          <button onClick={() => setError('')}>×</button>
        </div>
      )}

      {success && (
        <div className="orders-alert orders-alert-success">
          {success}
          <button onClick={() => setSuccess('')}>×</button>
        </div>
      )}

      <div className="orders-stats">
        <article className="orders-stat-card">
          <span>Всего заказов</span>
          <strong>{orders.length}</strong>
        </article>

        <article className="orders-stat-card">
          <span>В выборке</span>
          <strong>{filteredOrders.length}</strong>
        </article>

        <article className="orders-stat-card">
          <span>Общая сумма выборки</span>
          <strong>{formatMoney(totalAmount)}</strong>
        </article>
      </div>

      <div className="orders-filter-panel">
        <div className="orders-filter-heading">
          <h2>Фильтры</h2>
          <button
            className="orders-reset-button"
            onClick={() => {
              setDateFilter('');
              setStatusFilter('');
              setOfficeFilter('');
              setSearch('');
            }}
          >
            Сбросить
          </button>
        </div>

        <div className="orders-filters">
          <label>
            <span>Дата заказа</span>
            <input
              type="date"
              value={dateFilter}
              onChange={(event) => setDateFilter(event.target.value)}
            />
          </label>

          <label>
            <span>Статус</span>
            <select
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value)}
            >
              <option value="">Все статусы</option>
              {Object.entries(statusLabels).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>

          {!isEmployee && (
            <label>
              <span>ID офиса</span>
              <input
                type="number"
                min="1"
                placeholder="Например, 1"
                value={officeFilter}
                onChange={(event) => setOfficeFilter(event.target.value)}
              />
            </label>
          )}

          <label className="orders-search-field">
            <span>Поиск</span>
            <input
              type="search"
              placeholder="Номер, сотрудник, организация..."
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </label>
        </div>
      </div>

      <div className="orders-content-grid">
        <div className="orders-table-panel">
          <div className="orders-panel-heading">
            <div>
              <h2>Список заказов</h2>
              <span>{filteredOrders.length} записей</span>
            </div>
          </div>

          {loading ? (
            <div className="orders-empty">Загружаем заказы...</div>
          ) : filteredOrders.length === 0 ? (
            <div className="orders-empty">
              <span className="orders-empty-icon">📋</span>
              <strong>Заказы не найдены</strong>
              <p>Попробуйте изменить параметры фильтрации.</p>
            </div>
          ) : (
            <div className="orders-table-wrapper">
              <table className="orders-table">
                <thead>
                  <tr>
                    <th>Заказ</th>
                    {!isEmployee && <th>Сотрудник</th>}
                    <th>Офис</th>
                    <th>Дата</th>
                    <th>Сумма</th>
                    <th>Статус</th>
                  </tr>
                </thead>

                <tbody>
                  {filteredOrders.map((order) => (
                    <tr
                      key={order.id}
                      className={
                        selectedOrder?.id === order.id
                          ? 'selected-order-row'
                          : ''
                      }
                      onClick={() => void openOrder(order.id)}
                    >
                      <td>
                        <strong>№{order.id}</strong>
                      </td>

                      {!isEmployee && (
                        <td>{order.employee_name}</td>
                      )}

                      <td>{order.office_name}</td>
                      <td>{formatDate(order.order_date)}</td>
                      <td className="orders-amount">
                        {formatMoney(order.total_amount)}
                      </td>

                      <td>
                        <span
                          className={`order-status ${statusClasses[order.status]}`}
                        >
                          {statusLabels[order.status]}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <aside className="orders-details-panel">
          {!selectedOrder ? (
            <div className="orders-details-empty">
              <span className="orders-empty-icon">👈</span>
              <strong>Выберите заказ</strong>
              <p>
                Нажмите на заказ в списке, чтобы посмотреть его состав и
                подробную информацию.
              </p>
            </div>
          ) : detailsLoading ? (
            <div className="orders-empty">Загружаем заказ...</div>
          ) : (
            <div className="order-details">
              <div className="order-details-heading">
                <div>
                  <span>ПОДРОБНОСТИ ЗАКАЗА</span>
                  <h2>Заказ №{selectedOrder.id}</h2>
                </div>

                <button
                  className="orders-close-button"
                  onClick={() => setSelectedOrder(null)}
                  aria-label="Закрыть"
                >
                  ×
                </button>
              </div>

              <div className="order-details-status">
                <span
                  className={`order-status ${statusClasses[selectedOrder.status]}`}
                >
                  {statusLabels[selectedOrder.status]}
                </span>
                <strong>{formatMoney(selectedOrder.total_amount)}</strong>
              </div>

              <div className="order-details-info">
                <div>
                  <span>Сотрудник</span>
                  <strong>{selectedOrder.employee_name}</strong>
                </div>

                <div>
                  <span>Организация</span>
                  <strong>{selectedOrder.organization_name}</strong>
                </div>

                <div>
                  <span>Офис</span>
                  <strong>{selectedOrder.office_name}</strong>
                </div>

                <div>
                  <span>Дата заказа</span>
                  <strong>{formatDate(selectedOrder.order_date)}</strong>
                </div>

                <div>
                  <span>Меню</span>
                  <strong>{selectedOrder.menu_title}</strong>
                </div>

                <div>
                  <span>Создан</span>
                  <strong>{formatDateTime(selectedOrder.created_at)}</strong>
                </div>
              </div>

              <div className="order-details-section">
                <h3>Состав заказа</h3>

                {selectedOrder.items.length === 0 ? (
                  <p className="order-muted">В заказе нет позиций.</p>
                ) : (
                  <div className="order-items-list">
                    {selectedOrder.items.map((item) => (
                      <div className="order-item" key={item.id}>
                        <div>
                          <strong>{item.product_name}</strong>
                          <span>
                            {formatMoney(item.price)} × {item.quantity}
                          </span>
                        </div>

                        <strong>{formatMoney(item.subtotal)}</strong>
                      </div>
                    ))}
                  </div>
                )}

                <div className="order-total-row">
                  <span>Итого</span>
                  <strong>{formatMoney(selectedOrder.total_amount)}</strong>
                </div>
              </div>

              <div className="order-details-section">
                <h3>Комментарий к заказу</h3>
                <p className="order-comment">
                  {selectedOrder.comment || 'Комментарий не указан.'}
                </p>
              </div>

              {canManage && nextStatus && (
                <div className="order-action-section">
                  <h3>Управление заказом</h3>

                  <label>
                    <span>Комментарий к изменению статуса</span>
                    <textarea
                      value={statusComment}
                      onChange={(event) =>
                        setStatusComment(event.target.value)
                      }
                      placeholder="Необязательно"
                      maxLength={255}
                    />
                  </label>

                  <button
                    className="order-primary-button"
                    onClick={() => void handleStatusChange()}
                    disabled={actionLoading}
                  >
                    {actionLoading
                      ? 'Сохраняем...'
                      : `Изменить статус: ${statusLabels[nextStatus]}`}
                  </button>
                </div>
              )}

              {canCancelSelectedOrder && (
                <div className="order-action-section">
                  <button
                    className="order-cancel-button"
                    onClick={() => void handleCancelOrder()}
                    disabled={actionLoading}
                  >
                    {actionLoading ? 'Отменяем...' : 'Отменить заказ'}
                  </button>
                </div>
              )}

              <div className="order-details-section">
                <h3>История статусов</h3>

                {selectedOrder.status_history.length === 0 ? (
                  <p className="order-muted">
                    История изменений пока пуста.
                  </p>
                ) : (
                  <div className="order-history">
                    {selectedOrder.status_history.map((item) => (
                      <div className="order-history-item" key={item.id}>
                        <div className="order-history-dot" />

                        <div>
                          <strong>{statusLabels[item.new_status]}</strong>
                          <span>{formatDateTime(item.created_at)}</span>

                          {item.changed_by_name && (
                            <span>Изменил: {item.changed_by_name}</span>
                          )}

                          {item.comment && (
                            <p>{item.comment}</p>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </aside>
      </div>
    </section>
  );
}