import { useCallback, useEffect, useState } from 'react';
import {
  getKitchenStock,
  updateKitchenStock,
  type KitchenStockResponse,
  type KitchenStockItem,
  type StockHistoryEntry,
} from '../api/kitchenApi';
import './KitchenPages.css';

function localDate(): string {
  const now = new Date();
  const offset = now.getTimezoneOffset() * 60000;
  return new Date(now.getTime() - offset).toISOString().slice(0, 10);
}

function errorMessage(error: unknown): string {
  const value = error as {
    response?: { data?: Record<string, unknown> };
    message?: string;
  };
  const data = value.response?.data;
  if (data) {
    if (typeof data.detail === 'string') return data.detail;
    return Object.entries(data)
      .map(([key, item]) => `${key}: ${Array.isArray(item) ? item.join(' ') : String(item)}`)
      .join(' ');
  }
  return value.message || 'Не удалось выполнить запрос.';
}

function formatDateTime(value: string): string {
  return new Date(value).toLocaleString('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function actionClass(action: string): string {
  if (action === 'reserved') return 'history-reserved';
  if (action === 'released') return 'history-released';
  return 'history-prepared';
}

export default function KitchenPackingPage() {
  const [date, setDate] = useState(localDate());
  const [data, setData] = useState<KitchenStockResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [savingId, setSavingId] = useState<number | null>(null);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [quantities, setQuantities] = useState<Record<number, string>>({});
  const [additions, setAdditions] = useState<Record<number, string>>({});
  const [comments, setComments] = useState<Record<number, string>>({});
  const [expandedHistory, setExpandedHistory] = useState<number | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const result = await getKitchenStock(date);
      setData(result);
      setQuantities(Object.fromEntries(
        result.items.map((item) => [item.kitchen_product_id, String(item.prepared_quantity)])
      ));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [date]);

  useEffect(() => {
    void load();
  }, [load]);

  async function save(item: KitchenStockItem, mode: 'set' | 'add') {
    const raw = mode === 'set'
      ? quantities[item.kitchen_product_id]
      : additions[item.kitchen_product_id];

    const quantity = Number(raw);
    if (!Number.isInteger(quantity) || quantity < 0 || (mode === 'add' && quantity < 1)) {
      setError(mode === 'add'
        ? 'Для пополнения укажите целое число больше нуля.'
        : 'Количество должно быть целым неотрицательным числом.');
      return;
    }

    setSavingId(item.kitchen_product_id);
    setError('');
    setSuccess('');

    try {
      await updateKitchenStock({
        kitchen_product_id: item.kitchen_product_id,
        date,
        ...(mode === 'set' ? { prepared_quantity: quantity } : { add_quantity: quantity }),
        comment: comments[item.kitchen_product_id] || '',
      });
      setSuccess(mode === 'set'
        ? `Количество для «${item.product_name}» сохранено.`
        : `Для «${item.product_name}» добавлено ${quantity} порций.`);
      setAdditions((current) => ({ ...current, [item.kitchen_product_id]: '' }));
      await load();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSavingId(null);
    }
  }

  const items = data?.items ?? [];
  const totals = items.reduce(
    (result, item) => ({
      prepared: result.prepared + item.prepared_quantity,
      reserved: result.reserved + item.reserved_quantity,
      available: result.available + item.available_quantity,
    }),
    { prepared: 0, reserved: 0, available: 0 },
  );

  return (
    <main className="kitchen-page">
      <header className="kitchen-page-header">
        <div>
          <span className="kitchen-eyebrow">УПРАВЛЕНИЕ ЗАПАСАМИ</span>
          <h1>Комплектация</h1>
          <p>Указывайте приготовленные порции и пополняйте остатки в течение дня</p>
        </div>
        <button className="kitchen-button kitchen-button-light" onClick={() => void load()} disabled={loading}>
          Обновить
        </button>
      </header>

      <section className="kitchen-filter-panel">
        <label>
          <span>Дата комплектации</span>
          <input type="date" value={date} onChange={(event) => setDate(event.target.value)} />
        </label>
        {data && <div className="kitchen-date-caption">{data.kitchen.name}</div>}
      </section>

      {data && (
        <section className="kitchen-stats">
          <div className="kitchen-stat">
            <span>Приготовлено</span>
            <strong>{totals.prepared}</strong>
            <small>порций всего</small>
          </div>
          <div className="kitchen-stat">
            <span>Зарезервировано</span>
            <strong>{totals.reserved}</strong>
            <small>в активных заказах</small>
          </div>
          <div className="kitchen-stat kitchen-stat-highlight">
            <span>Доступно</span>
            <strong>{totals.available}</strong>
            <small>можно заказать</small>
          </div>
        </section>
      )}

      {error && <div className="kitchen-alert kitchen-alert-error">{error}</div>}
      {success && <div className="kitchen-alert kitchen-alert-success">{success}</div>}
      {loading && <div className="kitchen-empty">Загружаем остатки…</div>}

      {!loading && data && (
        <section className="kitchen-panel">
          <div className="kitchen-panel-heading">
            <div>
              <h2>Блюда и остатки</h2>
              <span>Резерв автоматически учитывается при оформлении заказов</span>
            </div>
            <span className="kitchen-count">{items.length}</span>
          </div>

          {items.length === 0 ? (
            <div className="kitchen-empty">
              Нет активных блюд. Суперадминистратор должен назначить ассортимент кухне.
            </div>
          ) : (
            <div className="kitchen-stock-list">
              {items.map((item) => (
                <article className="kitchen-stock-card" key={item.kitchen_product_id}>
                  <div className="kitchen-stock-main">
                    <div className="kitchen-stock-title">
                      <div>
                        <h3>{item.product_name}</h3>
                        <p>{item.organization_name}</p>
                      </div>
                      <strong>{Number(item.price).toLocaleString('ru-RU')} ₽</strong>
                    </div>

                    <div className="kitchen-stock-numbers">
                      <div><span>Приготовлено</span><strong>{item.prepared_quantity}</strong></div>
                      <div><span>Резерв</span><strong>{item.reserved_quantity}</strong></div>
                      <div className="available"><span>Доступно</span><strong>{item.available_quantity}</strong></div>
                    </div>

                    <div className="kitchen-stock-progress">
                      <div
                        className="kitchen-stock-progress-fill"
                        style={{ width: `${item.prepared_quantity > 0
                          ? Math.min(100, item.reserved_quantity / item.prepared_quantity * 100)
                          : 0}%` }}
                      />
                    </div>

                    <div className="kitchen-stock-actions">
                      <div className="kitchen-stock-action">
                        <label htmlFor={`prepared-${item.kitchen_product_id}`}>Установить всего порций</label>
                        <div className="kitchen-inline-form">
                          <input
                            id={`prepared-${item.kitchen_product_id}`}
                            type="number"
                            min={item.reserved_quantity}
                            step="1"
                            value={quantities[item.kitchen_product_id] ?? '0'}
                            onChange={(event) => setQuantities((current) => ({
                              ...current, [item.kitchen_product_id]: event.target.value,
                            }))}
                          />
                          <button
                            className="kitchen-button"
                            disabled={savingId === item.kitchen_product_id}
                            onClick={() => void save(item, 'set')}
                          >
                            Сохранить
                          </button>
                        </div>
                        <small>Нельзя установить меньше уже зарезервированного количества ({item.reserved_quantity})</small>
                      </div>

                      <div className="kitchen-stock-action">
                        <label htmlFor={`add-${item.kitchen_product_id}`}>Приготовили дополнительно</label>
                        <div className="kitchen-inline-form">
                          <input
                            id={`add-${item.kitchen_product_id}`}
                            type="number"
                            min="1"
                            step="1"
                            placeholder="Количество"
                            value={additions[item.kitchen_product_id] ?? ''}
                            onChange={(event) => setAdditions((current) => ({
                              ...current, [item.kitchen_product_id]: event.target.value,
                            }))}
                          />
                          <button
                            className="kitchen-button kitchen-button-secondary"
                            disabled={savingId === item.kitchen_product_id}
                            onClick={() => void save(item, 'add')}
                          >
                            Пополнить
                          </button>
                        </div>
                        <small>Добавит порции к текущему приготовленному количеству</small>
                      </div>
                    </div>

                    <div className="kitchen-comment-field">
                      <label htmlFor={`comment-${item.kitchen_product_id}`}>Комментарий к операции (необязательно)</label>
                      <input
                        id={`comment-${item.kitchen_product_id}`}
                        type="text"
                        maxLength={255}
                        placeholder="Например: приготовили дополнительную партию"
                        value={comments[item.kitchen_product_id] ?? ''}
                        onChange={(event) => setComments((current) => ({
                          ...current, [item.kitchen_product_id]: event.target.value,
                        }))}
                      />
                    </div>

                    <button
                      className="kitchen-history-toggle"
                      onClick={() => setExpandedHistory((current) =>
                        current === item.kitchen_product_id ? null : item.kitchen_product_id
                      )}
                    >
                      {expandedHistory === item.kitchen_product_id ? 'Скрыть историю' : `История операций (${item.history.length})`}
                      <span>{expandedHistory === item.kitchen_product_id ? '−' : '+'}</span>
                    </button>

                    {expandedHistory === item.kitchen_product_id && (
                      <History entries={item.history} />
                    )}
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>
      )}
    </main>
  );
}

function History({ entries }: { entries: StockHistoryEntry[] }) {
  if (!entries.length) {
    return <div className="kitchen-history-empty">Операций по этой дате пока нет.</div>;
  }

  return (
    <div className="kitchen-history">
      {entries.map((entry) => (
        <div className="kitchen-history-row" key={entry.id}>
          <div className={`kitchen-history-dot ${actionClass(entry.action)}`} />
          <div className="kitchen-history-content">
            <strong>{entry.action_label}</strong>
            <span>
              {entry.quantity > 0 ? `${entry.action === 'released' ? '−' : '+'}${entry.quantity} порц. · ` : ''}
              приготовлено {entry.prepared_after}, резерв {entry.reserved_after}
            </span>
            {entry.comment && <small>{entry.comment}</small>}
            <small>{entry.changed_by || 'Система'} · {new Date(entry.created_at).toLocaleString('ru-RU')}</small>
          </div>
          <time>{formatDateTime(entry.created_at)}</time>
        </div>
      ))}
    </div>
  );
}
