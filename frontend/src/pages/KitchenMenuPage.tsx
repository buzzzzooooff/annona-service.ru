import { useOfficeScope } from '../officeScope';

import { useCallback, useEffect, useState } from 'react';
import {
  getKitchenProducts,
  type KitchenProductsResponse,
} from '../api/kitchenApi';
import './KitchenPages.css';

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

function money(value: string): string {
  return `${Number(value).toLocaleString('ru-RU')} ₽`;
}


export default function KitchenMenuPage() {
  const { officeId, offices } = useOfficeScope();
  const [data, setData] = useState<KitchenProductsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      setData(await getKitchenProducts());
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const office = offices.find((item) => String(item.id) === officeId);
  const items = (data?.items ?? []).filter((item) => !office || (
    item.office_id ? item.office_id === office.id : item.organization_name === office.organization_name
  ));
  const activeItems = items.filter((item) => item.is_active);
  const inactiveItems = items.filter((item) => !item.is_active);

  return (
    <main className="kitchen-page">
      <header className="kitchen-page-header">
        <div>
          <span className="kitchen-eyebrow">РАБОТА КУХНИ</span>
          <h1>Меню кухни</h1>
          <p>Ассортимент блюд, назначенный вашей кухне</p>
        </div>
        <button className="kitchen-button kitchen-button-light" onClick={() => void load()} disabled={loading}>
          Обновить
        </button>
      </header>

      {data && (
        <section className="kitchen-info-strip">
          <div>
            <span>Кухня</span>
            <strong>{data.kitchen.name}</strong>
          </div>
          <div>
            <span>Активных блюд</span>
            <strong>{activeItems.length}</strong>
          </div>
          <div>
            <span>В архиве</span>
            <strong>{inactiveItems.length}</strong>
          </div>
        </section>
      )}

      {error && <div className="kitchen-alert kitchen-alert-error">{error}</div>}
      {loading && <div className="kitchen-empty">Загружаем ассортимент…</div>}

      {!loading && data && (
        <>
          <section className="kitchen-panel">
            <div className="kitchen-panel-heading">
              <div>
                <h2>Доступный ассортимент</h2>
                <span>Блюда, которые кухня может готовить</span>
              </div>
              <span className="kitchen-count">{activeItems.length}</span>
            </div>

            {activeItems.length === 0 ? (
              <div className="kitchen-empty">
                Для кухни пока не назначены активные блюда. Обратитесь к суперадминистратору.
              </div>
            ) : (
              <div className="kitchen-product-grid">
                {activeItems.map((item) => (
                  <article className="kitchen-product-card" key={item.id}>
                    <div className="kitchen-product-card-top">
                      <span className="kitchen-status kitchen-status-active">В меню кухни</span>
                      <strong>{money(item.price)}</strong>
                    </div>
                    <h3>{item.product_name}</h3>
                    <p>{item.office_name || item.organization_name}</p>
                    <div className="kitchen-product-card-bottom">
                      <span>Меню и план порций задаёт заведующий</span>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>

          {inactiveItems.length > 0 && (
            <section className="kitchen-panel">
              <div className="kitchen-panel-heading">
                <div>
                  <h2>Неактивные блюда</h2>
                  <span>Скрыты из текущего ассортимента кухни</span>
                </div>
                <span className="kitchen-count">{inactiveItems.length}</span>
              </div>
              <div className="kitchen-table-wrap">
                <table className="kitchen-table">
                  <thead><tr><th>Блюдо</th><th>Организация</th><th>Цена</th><th>Статус</th></tr></thead>
                  <tbody>
                    {inactiveItems.map((item) => (
                      <tr key={item.id}>
                        <td><strong>{item.product_name}</strong></td>
                        <td>{item.office_name || item.organization_name}</td>
                        <td>{money(item.price)}</td>
                        <td><span className="kitchen-status kitchen-status-muted">Неактивно</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
        </>
      )}
    </main>
  );
}
