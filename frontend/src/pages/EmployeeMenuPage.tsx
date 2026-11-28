
import { useEffect, useMemo, useState } from 'react';
import {
  createEmployeeOrder,
  getEmployeeMenus,
  type Menu,
  type MenuItem,
} from '../api/menusApi';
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
  const [menus, setMenus] = useState<Menu[]>([]);
  const [selectedMenuId, setSelectedMenuId] = useState<number | null>(null);
  const [quantities, setQuantities] = useState<Record<number, number>>({});
  const [comment, setComment] = useState('');
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [existingOrder, setExistingOrder] = useState<Order | null>(null);
  const [checkingOrder, setCheckingOrder] = useState(false);
  const [orderCheckError, setOrderCheckError] = useState('');
  const [orderRefreshKey, setOrderRefreshKey] = useState(0);

  async function loadMenus() {
    try {
      setLoading(true);
      setError('');

      const data = await getEmployeeMenus();
      const publishedMenus = data.filter((menu) => menu.is_published);

      setMenus(publishedMenus);

      setSelectedMenuId((current) => {
        if (current && publishedMenus.some((menu) => menu.id === current)) {
          return current;
        }

        return publishedMenus[0]?.id ?? null;
      });
    } catch (err: any) {
      setError(
        err?.response?.data?.detail ||
          'Не удалось загрузить меню. Попробуйте обновить страницу.',
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadMenus();
  }, []);

  const selectedMenu = useMemo(
    () => menus.find((menu) => menu.id === selectedMenuId) ?? null,
    [menus, selectedMenuId],
  );

  useEffect(() => {
    if (!selectedMenu) {
      setExistingOrder(null);
      setCheckingOrder(false);
      return;
    }

    let cancelled = false;
    setExistingOrder(null);
    setCheckingOrder(true);
    setOrderCheckError('');

    getOrders({ date: selectedMenu.date })
      .then((orders) => {
        if (!cancelled) {
          setExistingOrder(
            orders.find((order) => order.order_date === selectedMenu.date) ?? null,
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
  }, [selectedMenu?.date, orderRefreshKey]);

  const availableItems = useMemo(
    () =>
      selectedMenu?.items.filter((item) => item.is_available) ?? [],
    [selectedMenu],
  );

  const cartItems = useMemo(
    () =>
      availableItems.filter(
        (item) => (quantities[item.id] ?? 0) > 0,
      ),
    [availableItems, quantities],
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

  function changeQuantity(item: MenuItem, difference: number) {
    setQuantities((current) => {
      const next = Math.max(
        0,
        (current[item.id] ?? 0) + difference,
      );

      if (
        item.stock_quantity !== null &&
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
    if (!selectedMenu || cartItems.length === 0) {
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
        items,
        comment,
      );

      setSuccess(
        `Заказ №${order.id} успешно оформлен на ${formatDate(order.order_date)}.`,
      );

      setQuantities({});
      setComment('');
      setOrderRefreshKey((value) => value + 1);
    } catch (err: any) {
      const data = err?.response?.data;

      const message =
        data?.detail ||
        data?.items ||
        data?.non_field_errors?.[0] ||
        'Не удалось оформить заказ. Возможно, заказ на эту дату уже существует или блюдо закончилось.';

      setError(
        Array.isArray(message) ? message.join(' ') : String(message),
      );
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
        <span className="eyebrow">FOODOFFICE</span>
        <h1>Меню</h1>
        <p>Выберите блюда и оформите заказ на нужную дату.</p>
      </div>

      {error && (
        <div className="menu-message menu-error" role="alert">
          {error}
        </div>
      )}

      {success && (
        <div className="menu-message menu-success" role="status">
          {success}
        </div>
      )}

      {menus.length === 0 ? (
        <div className="menu-empty">
          <h2>Опубликованного меню пока нет</h2>
          <p>
            Когда кухня опубликует меню для вашей организации,
            оно появится здесь.
          </p>
          <button
            type="button"
            className="menu-secondary-button"
            onClick={() => void loadMenus()}
          >
            Обновить меню
          </button>
        </div>
      ) : (
        <>
          <div className="menu-date-selector">
            <label htmlFor="employee-menu-date">Дата меню</label>
            <select
              id="employee-menu-date"
              value={selectedMenuId ?? ''}
              onChange={(event) => {
                setSelectedMenuId(Number(event.target.value));
                setQuantities({});
                setError('');
                setSuccess('');
              }}
            >
              {menus.map((menu) => (
                <option key={menu.id} value={menu.id}>
                  {formatDate(menu.date)}
                  {menu.title ? ` — ${menu.title}` : ''}
                </option>
              ))}
            </select>
          </div>

          {selectedMenu && (
            <>
              <div className="employee-menu-heading">
                <div>
                  <h2>{selectedMenu.title || 'Меню на день'}</h2>
                  <p>{formatDate(selectedMenu.date)}</p>
                </div>
                <span className="menu-published-label">
                  Меню опубликовано
                </span>
              </div>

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

                            {soldOut ? (
                              <span className="employee-dish-unavailable">
                                Нет в наличии
                              </span>
                            ) : (
                              <div className="menu-quantity-control">
                                <button
                                  type="button"
                                  aria-label={`Уменьшить ${item.product_name}`}
                                  disabled={quantity === 0}
                                  onClick={() => changeQuantity(item, -1)}
                                >
                                  −
                                </button>

                                <span>{quantity}</span>

                                <button
                                  type="button"
                                  aria-label={`Добавить ${item.product_name}`}
                                  disabled={
                                    item.stock_quantity !== null &&
                                    quantity >= item.stock_quantity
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
              ) : existingOrder ? (
                <div className="menu-empty" role="status">
                  <h2>Заказ на эту дату уже оформлен</h2>
                  <p>Номер заказа: №{existingOrder.id}</p>
                  <p>Статус: {formatOrderStatus(existingOrder.status)}</p>
                  <p>Сумма: {formatPrice(existingOrder.total_amount)}</p>
                  {existingOrder.status === 'cancelled' && (
                    <p>Заказ отменён. Повторное оформление на эту дату невозможно.</p>
                  )}
                </div>
              ) : orderCheckError ? (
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
                  disabled={submitting || cartItems.length === 0}
                  onClick={() => void handleCreateOrder()}
                >
                  {submitting
                    ? 'Оформляем заказ...'
                    : 'Оформить заказ'}
                </button>
              </div>
              )}
            </>
          )}
        </>
      )}
    </section>
  );
}
