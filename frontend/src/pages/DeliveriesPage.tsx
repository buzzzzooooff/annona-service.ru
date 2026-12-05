import InlineConfirmation from '../components/InlineConfirmation';
import { useOfficeScope } from '../officeScope';
import WeeklyCalendar from '../components/WeeklyCalendar';
import { api, getApiErrorMessage } from '../api';
import { useAuth } from '../auth';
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
  'new',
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
  return getApiErrorMessage(error, 'Не удалось выполнить операцию с доставкой.');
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

function toDateTimeLocal(value: string, zone: string): string {
  return new Intl.DateTimeFormat('sv-SE', {
    timeZone: zone, year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
  }).format(new Date(value)).replace(' ', 'T');
}

function officeTimestamp(local: string, zone: string) {
  const target = Date.parse(`${local}Z`);
  let instant = target;
  for (let attempt = 0; attempt < 2; attempt++) {
    instant += target - Date.parse(`${toDateTimeLocal(new Date(instant).toISOString(), zone)}Z`);
  }
  return new Date(instant).toISOString();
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
  const admin = useAuth().user?.role === 'superadmin';
  const [options, setOptions] = useState<DeliveryOptions | null>(null);
  const [deliveries, setDeliveries] = useState<Delivery[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [selectedDelivery, setSelectedDelivery] = useState<Delivery | null>(null);

  const [date, setDate] = useState(localDate());
  const { officeId: scopeOffice } = useOfficeScope();
  const [localOffice, setOfficeId] = useState('');
  const officeId = scopeOffice || localOffice;
  const [confirmUndo, setConfirmUndo] = useState<number>();
  const [confirmation, setConfirmation] = useState<DeliveryStatus>();
  const [plannedArrival, setPlannedArrival] = useState('');
  const [plannedArrivalEdit, setPlannedArrivalEdit] = useState('');
  const [editTime, setEditTime] = useState(false);
  const [editInitialTime, setEditInitialTime] = useState(false);
  const [selectedOrderIds, setSelectedOrderIds] = useState<number[]>([]);
  const [statusComment, setStatusComment] = useState('');

  const [loading, setLoading] = useState(true);
  const [ordersLoading, setOrdersLoading] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const offices = options?.organizations.flatMap((organization) =>
    organization.offices.map((office) => ({ ...office, organizationId: organization.id }))) ?? [];
  const selectedOffice = offices.find((office) => String(office.id) === officeId);
  const visibleDeliveries = deliveries.filter((delivery) => delivery.delivery_date === date && (!scopeOffice || String(delivery.office) === scopeOffice));

  useEffect(() => {
    let active = true;
    setPlannedArrival('');
    setEditInitialTime(false);
    if (officeId && date) {
      api.get<{ planned_delivery_time: string | null }>(`/schedules/offices/${officeId}/effective/`, { params: { date } })
        .then(({ data }) => {
          if (active && data.planned_delivery_time) setPlannedArrival(`${date}T${data.planned_delivery_time.slice(0, 5)}`);
        }).catch((failure) => { if (active) setError(getErrorMessage(failure)); });
    }
    return () => { active = false; };
  }, [officeId, date]);

  const loadDeliveries = useCallback(async () => {
    const data = await getDeliveries({ date, office: scopeOffice });
    setDeliveries(data);
    setSelectedDelivery((current) => {
      return data.find((delivery) => delivery.id === current?.id) ?? data[0] ?? null;
    });
  }, [date, scopeOffice]);

  useEffect(() => { setSelectedDelivery(null); setConfirmation(undefined); }, [date, scopeOffice]);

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

        const firstOffice = data.organizations.flatMap(({ offices }) => offices)[0];
        if (firstOffice) setOfficeId(String(firstOffice.id));
      } catch (err) {
        if (active) setError(getErrorMessage(err));
      } finally {
        if (active) setLoading(false);
      }
    }

    if (admin) setLoading(false);
    else void initialize();

    return () => {
      active = false;
    };
  }, [admin]);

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

  const existingDelivery = deliveries.find((delivery) => String(delivery.office) === officeId &&
    ['planned', 'preparing', 'ready', 'on_the_way', 'delayed'].includes(delivery.status));
  const canAppend = Boolean(existingDelivery && ['planned', 'preparing', 'ready'].includes(existingDelivery.status));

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

    if (!options || !selectedOffice) {
      setError('Выберите офис.');
      return;
    }

    if (!selectedOrderIds.length) {
      setError('Выберите хотя бы один заказ.');
      return;
    }

    if (!plannedArrival && !canAppend) {
      setError('Укажите плановое время прибытия.');
      return;
    }

    setActionLoading(true);
    setError('');
    setSuccess('');

    try {
      const delivery = await createDelivery({
        kitchen_id: options.kitchen.id,
        organization_id: selectedOffice.organizationId,
        office_id: Number(officeId),
        delivery_date: date,
        append: canAppend,
        planned_arrival: canAppend ? undefined : officeTimestamp(plannedArrival, selectedOffice.timezone),
        order_ids: selectedOrderIds,
      });

      setSelectedOrderIds([]);
      setSuccess(`${delivery.reference}: заказы сохранены.`);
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
        officeTimestamp(plannedArrivalEdit, selectedDelivery.office_timezone),
      );
      setSelectedDelivery(updated);
      setPlannedArrivalEdit(toDateTimeLocal(updated.planned_arrival, updated.office_timezone));
      setEditTime(false);
      setSuccess('Плановое время прибытия обновлено.');
      await loadDeliveries();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setActionLoading(false);
    }
  }

  const latestStatus = selectedDelivery?.status_history[0];
  const undoStatus = latestStatus?.comment !== 'Исправление статуса доставки.'
    && latestStatus?.new_status === selectedDelivery?.status && latestStatus?.old_status;

  async function handleStatusChange(status: DeliveryStatus, prepareOrders = false, undo = false) {
    if (!selectedDelivery) return;

    if (!undo && status === 'delayed' && !statusComment.trim()) {
      setError('Укажите причину задержки.');
      return;
    }

    setConfirmation(undefined);
    setConfirmUndo(undefined);
    setActionLoading(true);
    setError('');
    setSuccess('');

    try {
      const data: ChangeDeliveryStatusData = {
        status,
        comment: statusComment.trim(),
        prepare_orders: prepareOrders,
        undo,
      };

      const updated = await changeDeliveryStatus(selectedDelivery.id, data);
      setSelectedDelivery(updated);
      setStatusComment('');
      setSuccess(`Статус доставки изменён: ${deliveryLabels[status]}.`);
      await Promise.all([loadDeliveries(), loadOrders()]);
    } catch (err) {
      const message = getErrorMessage(err);
      if (!undo && status === 'on_the_way' && !prepareOrders && message.includes('не все заказы готовы')) {
        setConfirmation('on_the_way');
        await loadDeliveries().catch(() => undefined);
      } else setError(message);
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

        <WeeklyCalendar date={date} onChange={setDate} caption={(day) => day === date ? 'Выбрано' : ''} />
        {!admin && (
        <div className="deliveries-filters">
          <label>
            <span>Офис</span>
            <select
              value={officeId}
              onChange={(event) => setOfficeId(event.target.value)}
              disabled={!offices.length || Boolean(scopeOffice)}
            >
              {offices.map((office) => (
                <option key={office.id} value={office.id}>
                  {office.name} — {office.city}
                </option>
              ))}
            </select>
          </label>
        </div>
        )}
      </section>

      <div className="deliveries-content-grid" style={admin ? { gridTemplateColumns: '1fr' } : undefined}>
        {!admin && (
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
              Для этого офиса и даты нет свободных заказов. Уже включённые заказы видны в списке доставок. Заказы, которые ранее отметили «В пути» или «Прибыл» без доставки, можно вернуть в статус «Готов к отправке» через «Заказы».
            </p>
          ) : (
            <div className="deliveries-order-list">
              <label className="delivery-order-row">
                <input type="checkbox" checked={availableOrders.length > 0 && availableOrders.every(({ id }) => selectedOrderIds.includes(id))}
                  onChange={(event) => setSelectedOrderIds(event.target.checked ? availableOrders.map(({ id }) => id) : [])} />
                <strong>Выбрать все заказы</strong>
              </label>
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

            {existingDelivery ? <p>{canAppend ? `Заказы будут добавлены в доставку ${existingDelivery.reference}.` : `Доставка ${existingDelivery.reference} уже отправлена.`}</p> : editInitialTime ? <label>
              <span>Плановое время прибытия по времени офиса</span>
              <input type="datetime-local" value={plannedArrival}
                onChange={(event) => setPlannedArrival(event.target.value)} required />
            </label> : <div>
              <strong>Плановое прибытие: {plannedArrival ? plannedArrival.slice(11) : 'время не задано в расписании'}</strong>{' '}
              <button type="button" className="deliveries-refresh" onClick={() => setEditInitialTime(true)}>Изменить</button>
            </div>}

            <button
              className="deliveries-primary-button"
              type="submit"
              disabled={
                actionLoading ||
                !officeId ||
                !selectedOrderIds.length || (existingDelivery ? !canAppend : !plannedArrival) ||
                ordersLoading
              }
            >
              {actionLoading ? 'Обработка...' : canAppend ? 'Добавить в доставку' : 'Создать доставку'}
            </button>
          </form>
        </section>

        )}
        <section className="deliveries-panel">
          <div className="deliveries-section-heading">
            <div>
              <h2>Доставки на {formatDate(date)}</h2>
              <span>{deliveries.length} всего</span>
            </div>
          </div>

          {visibleDeliveries.length === 0 ? (
            <p className="deliveries-empty">На эту дату доставок пока нет.</p>
          ) : (
            <div className="deliveries-list">
              {visibleDeliveries.map((delivery) => (
                <button
                  type="button"
                  key={delivery.id}
                  className={`deliveries-list-item ${
                    selectedDelivery?.id === delivery.id ? 'active' : ''
                  }`}
                  onClick={() => {
                    setSelectedDelivery(delivery);
                    setConfirmation(undefined);
                    setEditTime(false);
                    setPlannedArrivalEdit(toDateTimeLocal(delivery.planned_arrival, delivery.office_timezone));
                    setStatusComment('');
                    setError('');
                  }}
                >
                  <span className="deliveries-list-item-top">
                    <strong>{delivery.office_name} · {delivery.reference}</strong>
                    <span className={statusClass(delivery.status)}>
                      {deliveryLabels[delivery.status]}
                    </span>
                  </span>
                  <span className="deliveries-list-item-office">
                    прибытие {formatDateTime(delivery.planned_arrival)}
                  </span>
                </button>
              ))}
            </div>
          )}

          {selectedDelivery && (
            <div className="delivery-details">
              <div className="delivery-details-heading">
                <h3>{selectedDelivery.office_name} · {selectedDelivery.reference}</h3>
                <span className={statusClass(selectedDelivery.status)}>
                  {deliveryLabels[selectedDelivery.status]}
                </span>
              </div>

              <dl className="delivery-meta">
                <div>
                  <dt>Плановое прибытие</dt>
                  <dd>{toDateTimeLocal(selectedDelivery.planned_arrival, selectedDelivery.office_timezone).replace('T', ' · ')}</dd>
                  {['planned', 'preparing', 'ready'].includes(selectedDelivery.status) && !editTime &&
                    <button className="deliveries-refresh" type="button" onClick={() => { setPlannedArrivalEdit(toDateTimeLocal(selectedDelivery.planned_arrival, selectedDelivery.office_timezone)); setEditTime(true); }}>Изменить</button>}
                  {editTime && ['planned', 'preparing', 'ready'].includes(selectedDelivery.status) && (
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
              </dl>

              <h4>Состав доставки</h4>
              <div className="delivery-package-list">
                {selectedDelivery.packages.map((item) => (
                  <div key={item.id}>
                    <span>Пакет №{item.package_number}</span>
                    <strong>Заказ №{item.order_number}</strong>
                    <small>{item.employee_name}{!item.is_active && ' · Исключён из доставки'}</small>
                  </div>
                ))}
              </div>

              {selectedDelivery.delay_reason && (
                <p className="delivery-delay-reason">
                  Причина задержки: {selectedDelivery.delay_reason}
                </p>
              )}

              {confirmation && <InlineConfirmation
                message={confirmation === 'on_the_way'
                  ? `В доставке ${selectedDelivery.office_name} не все заказы готовы. Отметить готовыми заказы этой доставки и отправить её?`
                  : `Отменить доставку ${selectedDelivery.reference}?`}
                action={confirmation === 'on_the_way' ? 'Отметить готовыми и отправить' : 'Подтвердить отмену'}
                cancel={() => setConfirmation(undefined)}
                confirm={() => void handleStatusChange(confirmation, confirmation === 'on_the_way')}
                busy={actionLoading} />}
              {undoStatus && (confirmUndo === selectedDelivery.id
                ? <InlineConfirmation message={`Вернуть статус «${deliveryLabels[undoStatus]}»?`} action="Вернуть статус"
                  cancel={() => setConfirmUndo(undefined)} confirm={() => void handleStatusChange(undoStatus, false, true)} busy={actionLoading} />
                : <button className="deliveries-refresh" type="button" disabled={actionLoading}
                  onClick={() => setConfirmUndo(selectedDelivery.id)}>Вернуть предыдущий статус</button>)}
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
                      onClick={() => {
                        if (status === 'cancelled' || (status === 'on_the_way' && selectedDelivery.packages.some(
                          (pkg) => pkg.is_active && pkg.order_status !== 'ready',
                        ))) setConfirmation(status);
                        else void handleStatusChange(status);
                      }}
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
