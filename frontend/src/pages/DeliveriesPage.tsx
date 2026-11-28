import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  changeDeliveryStatus,
  createDelivery,
  getDeliveries,
  getDeliveryOptions,
  updateDeliveryPlannedArrival,
} from '../api/deliveriesApi';
import { getOrders } from '../api/ordersApi';
import type {
  ChangeDeliveryStatusData,
  Delivery,
  DeliveryOptions,
  DeliveryStatus,
} from '../types/deliveries';
import type { Order, OrderStatus } from '../types/orders';
import './DeliveriesPage.css';

const deliveryLabels: Record<DeliveryStatus, string> = {
  planned: 'Запланирована',
  preparing: 'Формируется',
  ready: 'Готова к отправке',
  on_the_way: 'В пути',
  delayed: 'Задерживается',
  arrived: 'Прибыла',
  cancelled: 'Отменена',
};

const orderLabels: Record<OrderStatus, string> = {
  new: 'Новый',
  accepted: 'Принят кухней',
  preparing: 'Готовится',
  packing: 'Комплектуется',
  ready: 'Готов к отправке',
  on_the_way: 'В пути',
  arrived: 'Прибыл',
  cancelled: 'Отменён',
};

const eligibleOrderStatuses: OrderStatus[] = [
  'accepted',
  'preparing',
  'packing',
  'ready',
];

function localDate(): string {
  const date = new Date();
  const offset = date.getTimezoneOffset() * 60000;
  return new Date(date.getTime() - offset).toISOString().slice(0, 10);
}

function getErrorMessage(error: unknown): string {
  const apiError = error as {
    response?: { data?: Record<string, unknown> };
    message?: string;
  };
  const data = apiError.response?.data;

  if (data) {
    if (typeof data.detail === 'string') return data.detail;

    return Object.entries(data)
      .map(([key, value]) => {
        const message = Array.isArray(value) ? value.join(' ') : String(value);
        return `${key}: ${message}`;
      })
      .join(' ');
  }

  return apiError.message || 'Произошла ошибка. Попробуйте ещё раз.';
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

function formatDate(value: string): string {
  if (!value) return '—';
  const [year, month, day] = value.split('-');
  return `${day}.${month}.${year}`;
}

function toDateTimeLocal(value: string): string {
  if (!value) return '';
  const date = new Date(value);
  const localDate = new Date(
    date.getTime() - date.getTimezoneOffset() * 60000,
  );
  return localDate.toISOString().slice(0, 16);
}

function statusClass(status: DeliveryStatus): string {
  return `delivery-status delivery-status-${status.replace('_', '-')}`;
}

function nextDeliveryStatuses(
  status: DeliveryStatus,
): DeliveryStatus[] {
  const transitions: Record<DeliveryStatus, DeliveryStatus[]> = {
    planned: ['preparing', 'cancelled'],
    preparing: ['ready', 'cancelled'],
    ready: ['on_the_way', 'cancelled'],
    on_the_way: ['arrived', 'delayed'],
    delayed: ['arrived'],
    arrived: [],
    cancelled: [],
  };

  return transitions[status];
}

export default function DeliveriesPage() {
  const [options, setOptions] = useState<DeliveryOptions | null>(null);
  const [deliveries, setDeliveries] = useState<Delivery[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [selectedDelivery, setSelectedDelivery] = useState<Delivery | null>(null);

  const [date, setDate] = useState(localDate());
  const [organizationId, setOrganizationId] = useState('');
  const [officeId, setOfficeId] = useState('');
  const [plannedArrival, setPlannedArrival] = useState(`${localDate()}T12:00`);
  const [plannedArrivalEdit, setPlannedArrivalEdit] = useState('');
  const [selectedOrderIds, setSelectedOrderIds] = useState<number[]>([]);
  const [statusComment, setStatusComment] = useState('');

  const [loading, setLoading] = useState(true);
  const [ordersLoading, setOrdersLoading] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const selectedOrganization = options?.organizations.find(
    (organization) => String(organization.id) === organizationId,
  );

  const offices = selectedOrganization?.offices ?? [];

  const loadDeliveries = useCallback(async () => {
    const data = await getDeliveries({ date });
    setDeliveries(data);
    setSelectedDelivery((current) => {
      if (!current) return null;
      return data.find((delivery) => delivery.id === current.id) ?? null;
    });
  }, [date]);

  const loadOrders = useCallback(async () => {
    if (!officeId || !date) {
      setOrders([]);
      return;
    }

    setOrdersLoading(true);

    try {
      const data = await getOrders({ date, office_id: officeId });
      setOrders(data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setOrdersLoading(false);
    }
  }, [date, officeId]);

  useEffect(() => {
    let active = true;

    async function initialize() {
      setLoading(true);
      setError('');

      try {
        const data = await getDeliveryOptions();
        if (!active) return;

        setOptions(data);

        const firstOrganization = data.organizations[0];
        if (firstOrganization) {
          setOrganizationId(String(firstOrganization.id));

          if (firstOrganization.offices[0]) {
            setOfficeId(String(firstOrganization.offices[0].id));
          }
        }
      } catch (err) {
        if (active) setError(getErrorMessage(err));
      } finally {
        if (active) setLoading(false);
      }
    }

    void initialize();

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    void loadDeliveries().catch((err) => setError(getErrorMessage(err)));
  }, [loadDeliveries]);

  useEffect(() => {
    setSelectedOrderIds([]);
    void loadOrders();
  }, [loadOrders]);

  const packagedOrderIds = useMemo(
    () => new Set(deliveries.flatMap((delivery) =>
      delivery.packages
        .filter((item) => item.is_active)
        .map((item) => item.order),
    )),
    [deliveries],
  );

  const availableOrders = useMemo(
    () => orders.filter(
      (order) =>
        eligibleOrderStatuses.includes(order.status) &&
        !packagedOrderIds.has(order.id),
    ),
    [orders, packagedOrderIds],
  );

  const selectedOrdersTotal = useMemo(
    () => availableOrders
      .filter((order) => selectedOrderIds.includes(order.id))
      .reduce((sum, order) => sum + Number(order.total_amount), 0),
    [availableOrders, selectedOrderIds],
  );

  function toggleOrder(orderId: number) {
    setSelectedOrderIds((current) =>
      current.includes(orderId)
        ? current.filter((id) => id !== orderId)
        : [...current, orderId],
    );
  }

  async function handleCreateDelivery(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!options || !organizationId || !officeId) {
      setError('Выберите организацию и офис.');
      return;
    }

    if (!selectedOrderIds.length) {
      setError('Выберите хотя бы один заказ.');
      return;
    }

    if (!plannedArrival) {
      setError('Укажите плановое время прибытия.');
      return;
    }

    setActionLoading(true);
    setError('');
    setSuccess('');

    try {
      const delivery = await createDelivery({
        kitchen_id: options.kitchen.id,
        organization_id: Number(organizationId),
        office_id: Number(officeId),
        delivery_date: date,
        planned_arrival: new Date(plannedArrival).toISOString(),
        order_ids: selectedOrderIds,
      });

      setSelectedOrderIds([]);
      setSuccess(`Доставка №${delivery.id} успешно создана.`);
      await Promise.all([loadDeliveries(), loadOrders()]);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setActionLoading(false);
    }
  }

  async function handlePlannedArrivalUpdate(
    event: React.FormEvent<HTMLFormElement>,
  ) {
    event.preventDefault();

    if (!selectedDelivery || !plannedArrivalEdit) {
      setError('Укажите новое плановое время прибытия.');
      return;
    }

    setActionLoading(true);
    setError('');
    setSuccess('');

    try {
      const updated = await updateDeliveryPlannedArrival(
        selectedDelivery.id,
        new Date(plannedArrivalEdit).toISOString(),
      );
      setSelectedDelivery(updated);
      setPlannedArrivalEdit(toDateTimeLocal(updated.planned_arrival));
      setSuccess('Плановое время прибытия обновлено.');
      await loadDeliveries();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setActionLoading(false);
    }
  }

  async function handleStatusChange(status: DeliveryStatus) {
    if (!selectedDelivery) return;

    if (status === 'delayed' && !statusComment.trim()) {
      setError('Укажите причину задержки.');
      return;
    }

    const confirmation =
      status === 'cancelled'
        ? window.confirm('Отменить эту доставку?')
        : true;

    if (!confirmation) return;

    setActionLoading(true);
    setError('');
    setSuccess('');

    try {
      const data: ChangeDeliveryStatusData = {
        status,
        comment: statusComment.trim(),
      };

      const updated = await changeDeliveryStatus(selectedDelivery.id, data);
      setSelectedDelivery(updated);
      setStatusComment('');
      setSuccess(`Статус доставки изменён: ${deliveryLabels[status]}.`);
      await Promise.all([loadDeliveries(), loadOrders()]);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setActionLoading(false);
    }
  }

  if (loading) {
    return <div className="deliveries-page"><p>Загрузка параметров доставки...</p></div>;
  }

  return (
    <div className="deliveries-page">
      <header className="deliveries-header">
        <div>
          <span className="deliveries-eyebrow">РАБОТА КУХНИ</span>
          <h1>Доставки</h1>
          <p>
            {options?.kitchen.name ?? 'Кухня'} · управление отправками в офисы
          </p>
        </div>

        <button
          className="deliveries-refresh"
          type="button"
          disabled={actionLoading || loading}
          onClick={() => {
            void Promise.all([loadDeliveries(), loadOrders()]);
          }}
        >
          Обновить
        </button>
      </header>

      {error && <div className="deliveries-alert deliveries-alert-error">{error}</div>}
      {success && <div className="deliveries-alert deliveries-alert-success">{success}</div>}

      <section className="deliveries-filter-panel">
        <div className="deliveries-section-heading">
          <h2>Параметры доставки</h2>
        </div>

        <div className="deliveries-filters">
          <label>
            <span>Дата доставки</span>
            <input
              type="date"
              value={date}
              onChange={(event) => {
                setDate(event.target.value);
                setPlannedArrival(`${event.target.value}T12:00`);
              }}
            />
          </label>

          <label>
            <span>Организация</span>
            <select
              value={organizationId}
              onChange={(event) => {
                const value = event.target.value;
                setOrganizationId(value);
                const organization = options?.organizations.find(
                  (item) => String(item.id) === value,
                );
                setOfficeId(
                  organization?.offices[0]
                    ? String(organization.offices[0].id)
                    : '',
                );
              }}
            >
              {options?.organizations.map((organization) => (
                <option key={organization.id} value={organization.id}>
                  {organization.name}
                </option>
              ))}
            </select>
          </label>

          <label>
            <span>Офис</span>
            <select
              value={officeId}
              onChange={(event) => setOfficeId(event.target.value)}
              disabled={!offices.length}
            >
              {offices.map((office) => (
                <option key={office.id} value={office.id}>
                  {office.name} — {office.city}
                </option>
              ))}
            </select>
          </label>
        </div>
      </section>

      <div className="deliveries-content-grid">
        <section className="deliveries-panel">
          <div className="deliveries-section-heading">
            <div>
              <h2>Заказы для доставки</h2>
              <span>{availableOrders.length} доступно</span>
            </div>
          </div>

          {ordersLoading ? (
            <p className="deliveries-empty">Загружаем заказы...</p>
          ) : !officeId ? (
            <p className="deliveries-empty">Выберите офис с доступными заказами.</p>
          ) : availableOrders.length === 0 ? (
            <p className="deliveries-empty">
              Нет заказов, доступных для включения в доставку на эту дату.
            </p>
          ) : (
            <div className="deliveries-order-list">
              {availableOrders.map((order) => (
                <label className="deliveries-order-row" key={order.id}>
                  <input
                    type="checkbox"
                    checked={selectedOrderIds.includes(order.id)}
                    onChange={() => toggleOrder(order.id)}
                    disabled={actionLoading}
                  />
                  <span className="deliveries-order-main">
                    <strong>Заказ №{order.id}</strong>
                    <small>{order.employee_name}</small>
                  </span>
                  <span className="deliveries-order-status">
                    {orderLabels[order.status]}
                  </span>
                  <strong className="deliveries-order-price">
                    {Number(order.total_amount).toLocaleString('ru-RU')} ₽
                  </strong>
                </label>
              ))}
            </div>
          )}

          <form className="deliveries-create-form" onSubmit={handleCreateDelivery}>
            <div className="deliveries-create-summary">
              <div>
                <span>Выбрано заказов</span>
                <strong>{selectedOrderIds.length}</strong>
              </div>
              <div>
                <span>Сумма заказов</span>
                <strong>{selectedOrdersTotal.toLocaleString('ru-RU')} ₽</strong>
              </div>
            </div>

            <label>
              <span>Плановое время прибытия</span>
              <input
                type="datetime-local"
                value={plannedArrival}
                onChange={(event) => setPlannedArrival(event.target.value)}
                required
              />
            </label>

            <button
              className="deliveries-primary-button"
              type="submit"
              disabled={
                actionLoading ||
                !officeId ||
                !selectedOrderIds.length ||
                ordersLoading
              }
            >
              {actionLoading ? 'Обработка...' : 'Создать доставку'}
            </button>
          </form>
        </section>

        <section className="deliveries-panel">
          <div className="deliveries-section-heading">
            <div>
              <h2>Доставки на {formatDate(date)}</h2>
              <span>{deliveries.length} всего</span>
            </div>
          </div>

          {deliveries.length === 0 ? (
            <p className="deliveries-empty">На эту дату доставок пока нет.</p>
          ) : (
            <div className="deliveries-list">
              {deliveries.map((delivery) => (
                <button
                  type="button"
                  key={delivery.id}
                  className={`deliveries-list-item ${
                    selectedDelivery?.id === delivery.id ? 'active' : ''
                  }`}
                  onClick={() => {
                    setSelectedDelivery(delivery);
                    setPlannedArrivalEdit(toDateTimeLocal(delivery.planned_arrival));
                    setStatusComment('');
                    setError('');
                  }}
                >
                  <span className="deliveries-list-item-top">
                    <strong>Доставка №{delivery.id}</strong>
                    <span className={statusClass(delivery.status)}>
                      {deliveryLabels[delivery.status]}
                    </span>
                  </span>
                  <span className="deliveries-list-item-office">
                    {delivery.packages[0]?.employee_name
                      ? `${delivery.package_count} пак.`
                      : `${delivery.package_count} пак.`}
                    {' · '}
                    прибытие {formatDateTime(delivery.planned_arrival)}
                  </span>
                </button>
              ))}
            </div>
          )}

          {selectedDelivery && (
            <div className="delivery-details">
              <div className="delivery-details-heading">
                <h3>Доставка №{selectedDelivery.id}</h3>
                <span className={statusClass(selectedDelivery.status)}>
                  {deliveryLabels[selectedDelivery.status]}
                </span>
              </div>

              <dl className="delivery-meta">
                <div>
                  <dt>Плановое прибытие</dt>
                  <dd>{formatDateTime(selectedDelivery.planned_arrival)}</dd>
                  {['planned', 'preparing', 'ready'].includes(selectedDelivery.status) && (
                    <form
                      className="delivery-arrival-edit"
                      onSubmit={handlePlannedArrivalUpdate}
                    >
                      <label>
                        <span>Изменить дату и время</span>
                        <input
                          type="datetime-local"
                          value={plannedArrivalEdit}
                          onChange={(event) => setPlannedArrivalEdit(event.target.value)}
                          required
                        />
                      </label>
                      <button
                        type="submit"
                        className="deliveries-primary-button"
                        disabled={actionLoading || !plannedArrivalEdit}
                      >
                        Сохранить время
                      </button>
                    </form>
                  )}
                </div>
                <div>
                  <dt>Отправление</dt>
                  <dd>{formatDateTime(selectedDelivery.actual_departure ?? '')}</dd>
                </div>
                <div>
                  <dt>Фактическое прибытие</dt>
                  <dd>{formatDateTime(selectedDelivery.actual_arrival ?? '')}</dd>
                </div>
                <div>
                  <dt>Количество пакетов</dt>
                  <dd>{selectedDelivery.package_count}</dd>
                </div>
              </dl>

              <h4>Состав доставки</h4>
              <div className="delivery-package-list">
                {selectedDelivery.packages.map((item) => (
                  <div key={item.id}>
                    <span>Пакет №{item.package_number}</span>
                    <strong>Заказ №{item.order_number}</strong>
                    <small>{item.employee_name}</small>
                  </div>
                ))}
              </div>

              {selectedDelivery.delay_reason && (
                <p className="delivery-delay-reason">
                  Причина задержки: {selectedDelivery.delay_reason}
                </p>
              )}

              {nextDeliveryStatuses(selectedDelivery.status).length > 0 && (
                <div className="delivery-actions">
                  {nextDeliveryStatuses(selectedDelivery.status).includes('delayed') && (
                    <label>
                      <span>Причина задержки</span>
                      <textarea
                        value={statusComment}
                        onChange={(event) => setStatusComment(event.target.value)}
                        placeholder="Укажите причину задержки"
                      />
                    </label>
                  )}

                  {nextDeliveryStatuses(selectedDelivery.status).map((status) => (
                    <button
                      type="button"
                      key={status}
                      className={
                        status === 'cancelled'
                          ? 'deliveries-danger-button'
                          : 'deliveries-primary-button'
                      }
                      disabled={actionLoading}
                      onClick={() => void handleStatusChange(status)}
                    >
                      {status === 'cancelled'
                        ? 'Отменить доставку'
                        : status === 'delayed'
                          ? 'Отметить задержку'
                          : `Статус: ${deliveryLabels[status]}`}
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
