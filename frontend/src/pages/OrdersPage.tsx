import InlineConfirmation from '../components/InlineConfirmation';
import { useOfficeScope } from '../officeScope';
import EmployeeOrdersPage from './EmployeeOrdersPage';
import { RefreshCw } from 'lucide-react';
import WeeklyCalendar, { isoDate } from '../components/WeeklyCalendar';
import { useSearchParams } from 'react-router-dom';
import { api, getApiErrorMessage } from '../api';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useAuth } from '../auth';
import {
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
  return getApiErrorMessage(error, 'Не удалось выполнить операцию с заказом.');
}

export default function OrdersPage() {
  const { user } = useAuth();
  return user?.role === 'employee' ? <EmployeeOrdersPage /> : <StaffOrdersPage />;
}

function StaffOrdersPage() {
  const { user } = useAuth();
  const [params] = useSearchParams();
  const initialOrderId = Number(params.get('order'));

  const [orders, setOrders] = useState<Order[]>([]);
  const [selectedOrder, setSelectedOrder] = useState<Order | null>(null);

  const [dateFilter, setDateFilter] = useState(params.get('date') ?? (user?.role === 'operator' ? isoDate(new Date()) : ''));
  const [bulkStatus, setBulkStatus] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const { officeId: officeFilter, setOfficeId: setOfficeFilter, offices } = useOfficeScope();
  const [confirmBulk, setConfirmBulk] = useState(false);
  const [confirmIssue, setConfirmIssue] = useState(false);
  const [statusTarget, setStatusTarget] = useState('');

  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [detailsLoading, setDetailsLoading] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [statusComment, setStatusComment] = useState('');
  const detailsRequestId = useRef(0);
  const [workDetails, setWorkDetails] = useState<{
    client_card: string; phone: string;
    schedule: { order_open_time: string | null; order_close_time: string | null; planned_delivery_time: string | null };
  }>();
  const [issueMessage, setIssueMessage] = useState('');
  const [issueAction, setIssueAction] = useState('');

  async function sendIssue(action = '') {
    if (!selectedOrder || !issueMessage.trim()) return;
    setActionLoading(true);
    setError('');
    try {
      await api.post(`/orders/${selectedOrder.id}/issue/`, {
        message: issueMessage, cancel: action === 'cancel',
        item: action && action !== 'cancel' ? Number(action) : null,
      });
      setSelectedOrder(await getOrder(selectedOrder.id));
      setIssueMessage('');
      setIssueAction('');
      await loadOrders();
      setSuccess('Сотруднику отправлено уведомление.');
    } catch (failure) {
      setError(getErrorMessage(failure));
    } finally {
      setActionLoading(false);
    }
  }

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

  useEffect(() => {
    setSelectedOrder(null);
    setConfirmBulk(false);
  }, [officeFilter]);

  const filteredOrders = useMemo(() => {
    const normalizedSearch = search.trim().toLowerCase();

    const scoped = orders.filter((order) => (!officeFilter || String(order.office) === officeFilter) && (!dateFilter || order.order_date === dateFilter));
    if (!normalizedSearch) return scoped;

    return scoped.filter((order) => {
      if (isEmployee) return String(order.id).includes(normalizedSearch);
      return (
        String(order.id).includes(normalizedSearch) ||
        order.employee_name.toLowerCase().includes(normalizedSearch) ||
        order.organization_name.toLowerCase().includes(normalizedSearch) ||
        order.office_name.toLowerCase().includes(normalizedSearch)
      );
    });
  }, [orders, search, isEmployee, officeFilter, dateFilter]);

  const kitchenStatuses: OrderStatus[] = ['new', 'accepted', 'preparing', 'packing', 'ready'];
  const bulkOrders = filteredOrders.filter((order) => kitchenStatuses.includes(order.status));
  async function saveBulkStatus() {
    if (!bulkStatus || !bulkOrders.length) return;
    setConfirmBulk(false);
    setActionLoading(true);
    setError('');
    try {
      await api.post('/orders/bulk-status/', { orders: bulkOrders.map(({ id }) => id), status: bulkStatus });
      await loadOrders();
      if (selectedOrder) await openOrder(selectedOrder.id);
      setSuccess('Статусы заказов обновлены.');
    } catch (failure) {
      setError(getErrorMessage(failure));
    } finally { setActionLoading(false); }
  }

  const openOrder = useCallback(async (orderId: number) => {
    const requestId = ++detailsRequestId.current;
    setDetailsLoading(true);
    setSelectedOrder(null);
    setStatusComment('');
    setStatusTarget('');
    setConfirmIssue(false);
    setWorkDetails(undefined);
    setIssueMessage('');
    setIssueAction('');
    setError('');
    setSuccess('');

    try {
      const order = await getOrder(orderId);
      if (requestId === detailsRequestId.current) {
        if (officeFilter && String(order.office) !== officeFilter) {
          setError('Этот заказ относится к другому офису.');
          return;
        }
        setSelectedOrder(order);
        if (canManage) {
          const { data } = await api.get(`/orders/${orderId}/work-details/`);
          if (requestId === detailsRequestId.current) setWorkDetails(data);
        }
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
  }, [canManage, officeFilter]);

  useEffect(() => {
    if (initialOrderId <= 0) return;
    const frame = window.requestAnimationFrame(() => { void openOrder(initialOrderId); });
    return () => window.cancelAnimationFrame(frame);
  }, [initialOrderId, openOrder]);

  async function handleStatusChange(target?: OrderStatus) {
    if (!selectedOrder) return;
    const nextStatus = target ?? nextStatuses[selectedOrder.status];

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
      setStatusTarget('');

      await loadOrders();
      const updatedOrder = await getOrder(selectedOrder.id);
      setSelectedOrder(updatedOrder);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setActionLoading(false);
    }
  }

  useEffect(() => { setConfirmBulk(false); }, [search, bulkStatus]);

  const totalAmount = filteredOrders.reduce(
    (sum, order) => sum + Number(order.total_amount),
    0,
  );

  return (
    <section className="orders-page">
      <div className="orders-header">
        <div>
          <span className="orders-eyebrow">АННОНА СЕРВИС</span>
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
          <RefreshCw size={16} aria-hidden="true" />
          Обновить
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
              setSearch('');
            }}
          >
            Сбросить
          </button>
        </div>

        <WeeklyCalendar date={dateFilter || isoDate(new Date())} onChange={setDateFilter}
          caption={(day) => day === dateFilter ? 'Выбрано' : ''} />
        <div className="orders-filters">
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
              <span>Офис</span>
              <select value={officeFilter} onChange={(event) => { setOfficeFilter(event.target.value); setSelectedOrder(null); }}>
                <option value="">Все офисы</option>
                {offices.map((office) => <option key={office.id} value={office.id}>{office.name}</option>)}
              </select>
            </label>
          )}

          <label className="orders-search-field">
            <span>Поиск</span>
            <input
              type="search"
              placeholder={isEmployee ? "Номер заказа" : "Номер, сотрудник, офис…"}
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </label>
        </div>
      </div>

      {canManage && bulkOrders.length > 0 && <div className="orders-filter-panel order-status-controls">
        <label>Статус для всех заказов из списка{' '}
          <select value={bulkStatus} onChange={(event) => setBulkStatus(event.target.value)}>
            <option value="">Выберите статус</option>
            {kitchenStatuses.map((status) => <option key={status} value={status}>{statusLabels[status]}</option>)}
          </select>
        </label>{' '}
        <button className="orders-reset-button" type="button" disabled={!bulkStatus || actionLoading || loading} onClick={() => setConfirmBulk(true)}>Изменить статус</button>
        {confirmBulk && <InlineConfirmation message={`Заказов в выборке: ${bulkOrders.length}. Новый статус: ${statusLabels[bulkStatus as OrderStatus] ?? '—'}.`} action="Применить" cancel={() => setConfirmBulk(false)} confirm={() => void saveBulkStatus()} busy={actionLoading} />}
      </div>}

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
                  <span>Дата доставки</span>
                  <strong>{formatDate(selectedOrder.order_date)}</strong>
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
                          <strong>{item.product_name}{item.is_unavailable && ' · Блюдо исключено'}</strong>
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

              {workDetails && (
                <div className="order-details-info">
                  <div><span>Номер карты клиента</span><strong>{workDetails.client_card || '—'}</strong></div>
                  <div><span>Телефон</span><strong>{workDetails.phone || '—'}</strong></div>
                  <div><span>Окно заказов</span><strong>{workDetails.schedule.order_open_time?.slice(0, 5) || '—'}–{workDetails.schedule.order_close_time?.slice(0, 5) || '—'}</strong></div>
                  <div><span>Доставка к</span><strong>{workDetails.schedule.planned_delivery_time?.slice(0, 5) || '—'}</strong></div>
                </div>
              )}

              {canManage && (
                <section className="order-action-section">
                  <h3>Сообщить о проблеме с заказом</h3>
                  <label>Сообщение сотруднику
                    <textarea maxLength={500} value={issueMessage} onChange={(event) => setIssueMessage(event.target.value)} />
                  </label>
                  <button className="order-primary-button" disabled={actionLoading || !issueMessage.trim()}
                    onClick={() => void sendIssue()}>Отправить уведомление</button>
                  {!['cancelled', 'on_the_way', 'arrived'].includes(selectedOrder.status) && (
                    <details>
                      <summary><span>Изменить состав или отменить заказ</span><span className="order-disclosure-arrow" aria-hidden="true" /></summary>
                      <label>Что изменить
                        <select value={issueAction} onChange={(event) => { setIssueAction(event.target.value); setConfirmIssue(false); }}>
                          <option value="">Выберите изменение</option>
                          <option value="cancel">Отменить заказ</option>
                          {selectedOrder.items.filter((item) => !item.is_unavailable).map((item) => (
                            <option key={item.id} value={item.id}>Исключить: {item.product_name}</option>
                          ))}
                        </select>
                      </label>
                      <button className="orders-reset-button" type="button" disabled={!issueAction || !issueMessage.trim() || actionLoading}
                        onClick={() => setConfirmIssue(true)}>Применить изменение</button>
                      {confirmIssue && <InlineConfirmation message="Изменить заказ и отправить сотруднику уведомление?"
                        action="Подтвердить" cancel={() => setConfirmIssue(false)} confirm={() => { setConfirmIssue(false); void sendIssue(issueAction); }} />}
                    </details>
                  )}
                </section>
              )}

              <div className="order-details-section">
                <h3>Комментарий к заказу</h3>
                <p className="order-comment">
                  {selectedOrder.comment || 'Комментарий не указан.'}
                </p>
              </div>

              {canManage && (kitchenStatuses.includes(selectedOrder.status) || selectedOrder.can_restore_delivery_status) && (
                <div className="order-action-section order-status-controls">
                  <h3>Изменить статус</h3>
                  <label>Новый статус
                    <select value={statusTarget} onChange={(event) => setStatusTarget(event.target.value)}>
                      <option value="">Выберите статус</option>
                      {(selectedOrder.can_restore_delivery_status ? (['ready'] as OrderStatus[]) : kitchenStatuses)
                        .filter((status) => status !== selectedOrder.status)
                        .map((status) => <option value={status} key={status}>{statusLabels[status]}</option>)}
                    </select>
                  </label>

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
                    onClick={() => void handleStatusChange(statusTarget as OrderStatus)}
                    disabled={actionLoading || !statusTarget}
                  >
                    {actionLoading ? 'Сохраняем…' : 'Сохранить статус'}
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