import EmployeeOrderActions from '../components/EmployeeOrderActions';
import { useAuth } from '../auth';
import './OrdersPage.css';
import InlineConfirmation from '../components/InlineConfirmation';
import { getApiErrorMessage } from '../api';

import { useEffect, useMemo, useRef, useState } from 'react';
import {
  createEmployeeOrder,
  getEmployeeMenus,
  type Menu,
  type MenuItem,
} from '../api/menusApi';
import WeeklyCalendar, { dateLabel, fullDate, isoDate } from '../components/WeeklyCalendar';
import { getOrders } from '../api/ordersApi';
import type { Order } from '../types/orders';
import './EmployeeMenuPage.css';

function formatPrice(value: string | number): string {
  return `${Number(value).toLocaleString('ru-RU', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })} ₽`;
}

function formatDate(value: string): string {
  return new Date(`${value}T00:00:00`).toLocaleDateString('ru-RU', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
  });
}

function splitDetails(value: string | null): string[] {
  if (!value) return [];

  return value
    .split(/[,;\n]/)
    .map((item) => item.trim())
    .filter(Boolean);
}

function formatOrderStatus(status: Order['status']): string {
  const labels: Record<Order['status'], string> = {
    new: 'Новый',
    accepted: 'Принят',
    preparing: 'Готовится',
    packing: 'Комплектуется',
    ready: 'Готов к отправке',
    on_the_way: 'В пути',
    arrived: 'Доставлен',
    cancelled: 'Отменён',
  };
  return labels[status];
}

export default function EmployeeMenuPage() {
  const { user } = useAuth();
  const [menus, setMenus] = useState<Menu[]>([]);
  const [receivedAt, setReceivedAt] = useState(0);
  const [clockTick, setClockTick] = useState(0);
  const menusLoading = useRef(false);
  const [selectedDate, setSelectedDate] = useState('');
  const [pendingDate, setPendingDate] = useState('');
  const [officeToday, setOfficeToday] = useState('');
  const [quantities, setQuantities] = useState<Record<number, number>>({});
  const [cartRevision, setCartRevision] = useState('');
  const [comment, setComment] = useState('');
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [existingOrder, setExistingOrder] = useState<Order | null>(null);
  const [checkingOrder, setCheckingOrder] = useState(false);
  const [orderCheckError, setOrderCheckError] = useState('');
  const [orderRefreshKey, setOrderRefreshKey] = useState(0);

  async function loadMenus(background = false) {
    if (menusLoading.current) return;
    menusLoading.current = true;
    try {
      if (!background) {
        setLoading(true);
        setError('');
      }

      const data = await getEmployeeMenus();
      const publishedMenus = data.filter((menu) => menu.is_published);

      setReceivedAt(performance.now());
      setMenus(publishedMenus);

      const zone = user?.office_timezone ?? publishedMenus.find((menu) => menu.schedule?.server_now)?.schedule?.timezone;
      const today = zone ? new Intl.DateTimeFormat('sv-SE', { timeZone: zone }).format(new Date()) : isoDate(new Date());
      setOfficeToday(today);
      setSelectedDate((current) => current || today);
    } catch (err: any) {
      if (!background) setError(
        err?.response?.data?.detail ||
          'Не удалось загрузить меню. Попробуйте обновить страницу.',
      );
    } finally {
      menusLoading.current = false;
      if (!background) setLoading(false);
    }
  }

  useEffect(() => {
    const refresh = () => {
      if (document.visibilityState === 'visible') void loadMenus(true);
    };
    void loadMenus();
    const poll = window.setInterval(refresh, 30_000);
    document.addEventListener('visibilitychange', refresh);
    return () => {
      window.clearInterval(poll);
      document.removeEventListener('visibilitychange', refresh);
    };
  }, []);

  const selectedMenu = useMemo(
    () => menus.find((menu) => menu.date === selectedDate) ?? null,
    [menus, selectedDate],
  );

  const schedule = selectedMenu?.schedule;
  const opensAt = Date.parse(schedule?.opens_at ?? '');
  const closesAt = Date.parse(schedule?.closes_at ?? '');
  const serverNow = Date.parse(schedule?.server_now ?? '');

  const clock = useMemo(() => {
    const now = serverNow + performance.now() - receivedAt;
    return {
      state: Number.isFinite(now) ? now < opensAt ? 'upcoming' : now < closesAt ? 'open' : 'closed' : undefined,
      nextChange: now < opensAt ? opensAt - now : now < closesAt ? closesAt - now : undefined,
    };
  }, [opensAt, closesAt, serverNow, receivedAt, clockTick]);

  const orderState = schedule?.state === 'unconfigured' ? schedule.state : clock.state ?? schedule?.state;

  useEffect(() => {
    if (clock.nextChange === undefined || schedule?.state === 'unconfigured') return;
    const timeout = window.setTimeout(
      () => setClockTick((tick) => tick + 1),
      Math.min(2_147_483_647, Math.ceil(clock.nextChange)),
    );
    return () => window.clearTimeout(timeout);
  }, [clock.nextChange, schedule?.state, clockTick]);

  function showTime(value?: string | null) {
    return value && schedule
      ? new Intl.DateTimeFormat('ru-RU', { timeZone: schedule.timezone, hour: '2-digit', minute: '2-digit' }).format(new Date(value))
      : '—';
  }

  useEffect(() => {
    if (!selectedDate) {
      setExistingOrder(null);
      setCheckingOrder(false);
      return;
    }

    let cancelled = false;
    setExistingOrder(null);
    setCheckingOrder(true);
    setOrderCheckError('');

    getOrders({ date: selectedDate })
      .then((orders) => {
        if (!cancelled) {
          setExistingOrder(
            orders.find((order) => order.order_date === selectedDate) ?? null,
          );
        }
      })
      .catch(() => {
        if (!cancelled) {
          setOrderCheckError('Не удалось проверить наличие заказа. Повторите попытку.');
        }
      })
      .finally(() => {
        if (!cancelled) setCheckingOrder(false);
      });

    return () => {
      cancelled = true;
    };
  }, [selectedDate, orderRefreshKey]);

  const cartItems = useMemo(
    () => selectedMenu?.items.filter((item) => (quantities[item.id] ?? 0) > 0) ?? [],
    [selectedMenu, quantities],
  );

  const totalQuantity = cartItems.reduce(
    (sum, item) => sum + (quantities[item.id] ?? 0),
    0,
  );

  const totalPrice = cartItems.reduce(
    (sum, item) =>
      sum + Number(item.price) * (quantities[item.id] ?? 0),
    0,
  );

  const budget = selectedMenu?.budget;
  const overBudget = Boolean(budget && Math.round(totalPrice * 100) > Math.round(Number(budget.remaining) * 100));

  const cartHasItems = Object.values(quantities).some((quantity) => quantity > 0);
  const cartChanged = cartHasItems && cartRevision !== selectedMenu?.checkout_revision;

  function clearCart() {
    setQuantities({});
    setCartRevision('');
  }

  function changeQuantity(item: MenuItem, difference: number) {
    if (orderState !== 'open' || submitting || !selectedMenu || cartChanged || existingOrder || checkingOrder || orderCheckError) return;
    if (!cartHasItems && difference > 0) setCartRevision(selectedMenu.checkout_revision);
    setQuantities((current) => {
      const next = Math.max(
        0,
        (current[item.id] ?? 0) + difference,
      );

      if (
        difference > 0 && item.stock_quantity !== null &&
        next > item.stock_quantity
      ) {
        return current;
      }

      return {
        ...current,
        [item.id]: next,
      };
    });
  }

  async function handleCreateOrder() {
    if (existingOrder || checkingOrder || orderCheckError || !selectedMenu || !cartRevision || orderState !== 'open' || cartItems.length === 0) {
      setError('Добавьте хотя бы одно блюдо в заказ.');
      return;
    }

    try {
      setSubmitting(true);
      setError('');
      setSuccess('');

      const items = cartItems.map((item) => ({
        menu_item_id: item.id,
        quantity: quantities[item.id],
      }));

      const order = await createEmployeeOrder(
        selectedMenu.id,
        cartRevision,
        items,
        comment,
      );

      setSuccess(
        `Заказ №${order.id} успешно оформлен на ${formatDate(order.order_date)}.`,
      );

      clearCart();
      setComment('');
      setOrderRefreshKey((value) => value + 1);
    } catch (err: any) {
      const data = err?.response?.data;
      if ([404, 409].includes(err?.response?.status)) {
        clearCart();
        await loadMenus(true);
        setError(err.response.status === 409
          ? data?.detail || 'Меню или цены изменились. Соберите заказ заново.'
          : 'Меню больше недоступно. Заказ не оформлен.');
        return;
      }

      setError(getApiErrorMessage(err, 'Не удалось оформить заказ. Повторите попытку.'));
      await loadMenus(true);
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) {
    return (
      <section className="employee-menu-page">
        <div className="menu-loading">Загружаем меню...</div>
      </section>
    );
  }

  return (
    <section className="employee-menu-page">
      <div className="welcome-block">
        <h1>Оформить заказ</h1>
        <p>Выберите блюда и оформите заказ на нужную дату.</p>
      </div>

      {error && (
        <div className="menu-message menu-error" role="alert">
          {error}
        </div>
      )}

      {cartChanged && (
        <div className="menu-message menu-error" role="status">
          Меню или цены изменились. Проверьте блюда и соберите заказ заново.
          <div>
            <button type="button" className="menu-secondary-button" onClick={clearCart}>
              Очистить корзину
            </button>
          </div>
        </div>
      )}

      {success && (
        <div className="menu-message menu-success" role="status">
          {success}
        </div>
      )}

      {selectedDate && (
        <>
          <WeeklyCalendar date={selectedDate} disabled={submitting} caption={(date) => {
            const past = date < (officeToday || isoDate(new Date()));
            return { text: past ? 'Прошедшая дата' : menus.some((menu) => menu.date === date) ? 'Есть меню' : 'Нет меню',
              shortText: past ? 'Прошло' : undefined,
              tone: past ? 'past' : menus.some((menu) => menu.date === date) ? 'available' : undefined };
          }} onChange={(date) => {
            if (date === selectedDate) return;
            if (cartHasItems) { setPendingDate(date); return; }
            setSelectedDate(date);
            clearCart();
            setError('');
            setSuccess('');
          }} />
          {pendingDate && <InlineConfirmation message="При смене даты текущая корзина очистится."
            action="Перейти к другой дате" cancel={() => setPendingDate('')} confirm={() => {
              setSelectedDate(pendingDate);
              setPendingDate('');
              clearCart();
              setError('');
              setSuccess('');
            }} />}

          {existingOrder?.order_date === selectedDate && <article className="employee-menu-existing">
            <header className="employee-order-header">
              <div><p>{dateLabel(selectedDate, fullDate)}</p><h2>Заказ №{existingOrder.id}</h2></div>
              <span className="employee-order-status" data-status={existingOrder.status}>{formatOrderStatus(existingOrder.status)}</span>
            </header>
            <div className="employee-order-total"><span>Итого</span><strong>{formatPrice(existingOrder.total_amount)}</strong></div>
            {existingOrder.status === 'cancelled' && <p>Повторное оформление на эту дату недоступно.</p>}
            <EmployeeOrderActions key={existingOrder.id} order={existingOrder} onChange={(updated) => {
              setExistingOrder((current) => current?.id === updated.id ? updated : current);
              if (updated.status === 'cancelled') void loadMenus(true);
            }} />
          </article>}

          {!selectedMenu && <div className="menu-empty employee-date-empty">
            <h2>{dateLabel(selectedDate, fullDate)}</h2>
            <p>Меню на эту дату пока не опубликовано.</p>
            <button type="button" className="menu-secondary-button" onClick={() => void loadMenus(true)}>Обновить меню</button>
          </div>}

          {selectedMenu && (
            <>
              <div className="employee-menu-heading">
                <div>
                  <h2>{selectedMenu.title || 'Меню на день'}</h2>
                  <p>{formatDate(selectedMenu.date)}</p>
                </div>
                <div className="employee-delivery-window">
                  <p><span>Доставка</span><strong>{schedule?.delivery_at ? `к ${showTime(schedule.delivery_at)}` : 'Время не указано'}</strong></p>
                  <p><span>Приём заказов</span><strong>{schedule?.opens_at && schedule.closes_at
                    ? `${showTime(schedule.opens_at)}–${showTime(schedule.closes_at)}` : 'Расписание не настроено'}</strong></p>
                </div>
              </div>

              <div className="employee-menu-body">
              {selectedMenu.items.length === 0 ? (
                <div className="menu-empty">
                  В этом меню пока нет блюд.
                </div>
              ) : (
                <div className="employee-dishes-grid">
                  {selectedMenu.items.map((item) => {
                    const quantity = quantities[item.id] ?? 0;
                    const ingredients = splitDetails(item.ingredients);
                    const allergens = splitDetails(item.allergens);

                    const soldOut =
                      !item.is_available ||
                      (item.stock_quantity !== null &&
                        item.stock_quantity <= 0);

                    return (
                      <article
                        className="employee-dish-card"
                        key={item.id}
                      >
                        {item.photo ? (
                          <img
                            className="employee-dish-photo"
                            src={item.photo}
                            alt={item.product_name}
                          />
                        ) : (
                          <div className="employee-dish-placeholder">
                            <span>Нет фотографии</span>
                          </div>
                        )}

                        <div className="employee-dish-content">
                          {item.category_name && (
                            <span className="employee-dish-category">
                              {item.category_name}
                            </span>
                          )}

                          <h3>{item.product_name}</h3>
                          {(item.weight_grams != null || item.is_halal || item.energy_kcal != null) && (
                            <div className="employee-dish-badges">
                              {item.weight_grams != null && <small>{item.weight_grams} г</small>}
                              {item.is_halal && <small>Халяль</small>}
                              {item.energy_kcal != null && <small>{item.energy_kcal} Ккал</small>}
                            </div>
                          )}

                          {ingredients.length > 0 && (
                            <div className="employee-dish-details">
                              <strong>Состав:</strong>
                              <span>{ingredients.join(', ')}</span>
                            </div>
                          )}

                          {allergens.length > 0 && (
                            <div className="employee-dish-allergens">
                              <strong>Аллергены:</strong>
                              <span>{allergens.join(', ')}</span>
                            </div>
                          )}

                          <div className="employee-dish-bottom">
                            <strong className="employee-dish-price">
                              {formatPrice(item.price)}
                            </strong>

                            {orderState !== 'open' || existingOrder ? null : soldOut ? (
                              <span className="employee-dish-unavailable">
                                Нет в наличии
                              </span>
                            ) : (
                              <div className="menu-quantity-control">
                                <button
                                  type="button"
                                  aria-label={`Уменьшить ${item.product_name}`}
                                  disabled={quantity === 0 || Boolean(existingOrder) || checkingOrder || Boolean(orderCheckError)}
                                  onClick={() => changeQuantity(item, -1)}
                                >
                                  −
                                </button>

                                <span>{quantity}</span>

                                <button
                                  type="button"
                                  aria-label={`Добавить ${item.product_name}`}
                                  disabled={
                                    Boolean(existingOrder) || checkingOrder || Boolean(orderCheckError) || (item.stock_quantity !== null &&
                                    quantity >= item.stock_quantity)
                                  }
                                  onClick={() => changeQuantity(item, 1)}
                                >
                                  +
                                </button>
                              </div>
                            )}
                          </div>
                        </div>
                      </article>
                    );
                  })}
                </div>
              )}

              {checkingOrder ? (
                <div className="menu-empty">
                  Проверяем наличие заказа на эту дату...
                </div>
              ) : existingOrder ? null : orderCheckError ? (
                <div className="menu-message menu-error" role="alert">
                  {orderCheckError}
                  <button
                    type="button"
                    className="menu-secondary-button"
                    onClick={() => setOrderRefreshKey((value) => value + 1)}
                  >
                    Проверить ещё раз
                  </button>
                </div>
              ) : orderState !== 'open' ? (
                <div className="menu-empty">{orderState === 'upcoming' ? 'Приём заказов ещё не открыт' : 'Приём заказов на эту дату закрыт'}</div>
              ) : (
              <div className="employee-cart">
                <div className="employee-cart-heading">
                  <div>
                    <h2>Ваш заказ</h2>
                    <p>
                      Выбрано блюд: {totalQuantity}
                    </p>
                  </div>

                  <strong>{formatPrice(totalPrice)}</strong>
                </div>

                {budget && <dl className="employee-cart-budget">
                  <div><dt>Дневной лимит</dt><dd>{formatPrice(budget.amount)}</dd></div>
                  <div><dt>Осталось на сегодня</dt><dd>{formatPrice(Math.max(0, Number(budget.remaining) - totalPrice))}</dd></div>
                </dl>}
                {overBudget && <p className="menu-message menu-error" role="status">Лимит превышен на {formatPrice(totalPrice - Number(budget?.remaining))}. Уберите часть блюд.</p>}

                {cartItems.length > 0 ? (
                  <div className="employee-cart-items">
                    {cartItems.map((item) => (
                      <div className="employee-cart-item" key={item.id}>
                        <span>
                          {item.product_name} × {quantities[item.id]}
                        </span>
                        <strong>
                          {formatPrice(
                            Number(item.price) * quantities[item.id],
                          )}
                        </strong>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="employee-cart-empty">
                    Вы пока не добавили блюда.
                  </p>
                )}

                <label
                  className="employee-comment-label"
                  htmlFor="employee-order-comment"
                >
                  Комментарий к заказу
                </label>

                <textarea
                  id="employee-order-comment"
                  value={comment}
                  onChange={(event) => setComment(event.target.value)}
                  placeholder="Например, пожелания к заказу"
                  rows={3}
                  maxLength={2000}
                />

                <button
                  type="button"
                  className="employee-order-button"
                  disabled={submitting || overBudget || cartItems.length === 0 || orderState !== 'open'}
                  onClick={() => void handleCreateOrder()}
                >
                  {submitting ? 'Оформляем заказ…' : 'Оформить заказ'}
                </button>
              </div>
              )}
              </div>
            </>
          )}
        </>
      )}
    </section>
  );
}
