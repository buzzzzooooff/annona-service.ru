import { useEffect, useMemo, useState } from 'react';
import type { Kitchen, Organization } from '../types/admin';
import {
  assignKitchenProduct,
  getKitchenProducts,
  type KitchenProduct,
} from '../api/kitchenApi';
import { getOrganizationProducts } from '../api/catalogApi';
import './KitchenAssortmentPanel.css';

interface OrganizationProduct {
  id: number;
  organization: number;
  organization_name: string;
  product: number;
  product_name: string;
  price: string | number;
  is_available: boolean;
}

interface Props {
  kitchens: Kitchen[];
  organizations: Organization[];
}

function asList<T>(data: unknown): T[] {
  if (Array.isArray(data)) return data as T[];

  if (
    data &&
    typeof data === 'object' &&
    'results' in data &&
    Array.isArray((data as { results: unknown }).results)
  ) {
    return (data as { results: T[] }).results;
  }

  return [];
}

function formatPrice(value: string | number): string {
  return `${Number(value).toLocaleString('ru-RU')} ₽`;
}

export default function KitchenAssortmentPanel({
  kitchens,
  organizations,
}: Props) {
  const [selectedKitchen, setSelectedKitchen] = useState<number | ''>('');
  const [assigned, setAssigned] = useState<KitchenProduct[]>([]);
  const [catalog, setCatalog] = useState<OrganizationProduct[]>([]);
  const [loading, setLoading] = useState(false);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  useEffect(() => {
    if (!selectedKitchen && kitchens.length) {
      setSelectedKitchen(kitchens[0].id);
    }

    if (
      selectedKitchen &&
      !kitchens.some((kitchen) => kitchen.id === selectedKitchen)
    ) {
      setSelectedKitchen(kitchens[0]?.id || '');
    }
  }, [kitchens, selectedKitchen]);

  const kitchen = kitchens.find(
    (item) => item.id === selectedKitchen,
  );

  const kitchenOrganizations = useMemo(
    () =>
      organizations.filter((organization) =>
        kitchen?.organizations.includes(organization.id),
      ),
    [organizations, kitchen],
  );

  async function load() {
    if (!selectedKitchen || !kitchen) {
      setAssigned([]);
      setCatalog([]);
      return;
    }

    setLoading(true);
    setError('');

    try {
      const [assignedData, catalogResponses] = await Promise.all([
        getKitchenProducts(selectedKitchen),
        Promise.all(
          kitchenOrganizations.map((organization) =>
            getOrganizationProducts(organization.id),
          ),
        ),
      ]);

      setAssigned(assignedData.items);

      const products = catalogResponses.flatMap((response) =>
        asList<OrganizationProduct>(response),
      );

      setCatalog(products);
    } catch (loadError: any) {
      setError(
        loadError?.response?.data?.detail ||
        'Не удалось загрузить ассортимент кухни.',
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
  }, [selectedKitchen, kitchenOrganizations.length]);

  const assignedByProduct = useMemo(
    () =>
      new Map(
        assigned.map((item) => [
          item.organization_product_id,
          item,
        ]),
      ),
    [assigned],
  );

  async function toggleProduct(
    product: OrganizationProduct,
    current: KitchenProduct | undefined,
  ) {
    if (!selectedKitchen) return;

    const nextActive = current ? !current.is_active : true;

    setBusyId(product.id);
    setError('');
    setSuccess('');

    try {
      await assignKitchenProduct({
        kitchen_id: selectedKitchen,
        organization_product_id: product.id,
        is_active: nextActive,
      });

      setSuccess(
        nextActive
          ? `«${product.product_name}» назначено кухне.`
          : `«${product.product_name}» отключено.`,
      );

      await load();
    } catch (saveError: any) {
      setError(
        saveError?.response?.data?.detail ||
        'Не удалось изменить ассортимент.',
      );
    } finally {
      setBusyId(null);
    }
  }

  const availableCount = catalog.filter(
    (item) => item.is_available,
  ).length;

  return (
    <section className="assortment-panel">
      <div className="assortment-heading">
        <div>
          <h2>Ассортимент кухни</h2>
          <p>
            Назначайте кухне блюда из каталога обслуживаемых организаций.
          </p>
        </div>
      </div>

      <label className="assortment-select">
        <span>Выберите кухню</span>
        <select
          value={selectedKitchen}
          onChange={(event) =>
            setSelectedKitchen(Number(event.target.value) || '')
          }
        >
          {kitchens.map((item) => (
            <option key={item.id} value={item.id}>
              {item.name} — {item.city}
            </option>
          ))}
        </select>
      </label>

      {!kitchens.length ? (
        <div className="assortment-empty">
          Сначала создайте хотя бы одну кухню.
        </div>
      ) : !kitchenOrganizations.length ? (
        <div className="assortment-empty">
          У этой кухни пока нет обслуживаемых организаций.
          Отредактируйте кухню и укажите организации.
        </div>
      ) : (
        <>
          <div className="assortment-meta">
            <span>
              Организаций: <strong>{kitchenOrganizations.length}</strong>
            </span>
            <span>
              Блюд в каталоге: <strong>{availableCount}</strong>
            </span>
            <span>
              Назначено кухне: <strong>{assigned.length}</strong>
            </span>
          </div>

          <div className="assortment-orgs">
            {kitchenOrganizations.map((organization) => (
              <span key={organization.id}>
                {organization.name}
              </span>
            ))}
          </div>

          {error && (
            <div className="admin-alert">{error}</div>
          )}

          {success && (
            <div className="assortment-success">{success}</div>
          )}

          {loading ? (
            <div className="assortment-empty">
              Загружаем ассортимент...
            </div>
          ) : catalog.length === 0 ? (
            <div className="assortment-empty">
              В каталоге этих организаций пока нет блюд.
            </div>
          ) : (
            <div className="assortment-table-wrap">
              <table className="assortment-table">
                <thead>
                  <tr>
                    <th>Блюдо</th>
                    <th>Организация</th>
                    <th>Цена</th>
                    <th>Статус кухни</th>
                    <th>Действие</th>
                  </tr>
                </thead>
                <tbody>
                  {catalog.map((product) => {
                    const current = assignedByProduct.get(product.id);
                    const active = current?.is_active === true;
                    const canAssign = product.is_available;

                    return (
                      <tr key={product.id}>
                        <td>
                          <strong>{product.product_name}</strong>
                        </td>
                        <td>{product.organization_name}</td>
                        <td>{formatPrice(product.price)}</td>
                        <td>
                          {current ? (
                            <span
                              className={`admin-status ${
                                active ? 'active' : 'inactive'
                              }`}
                            >
                              {active ? 'Активно' : 'Отключено'}
                            </span>
                          ) : (
                            <span className="assortment-not-assigned">
                              Не назначено
                            </span>
                          )}
                        </td>
                        <td>
                          {current ? (
                            <button
                              className={
                                active
                                  ? 'assortment-disable'
                                  : 'assortment-enable'
                              }
                              type="button"
                              disabled={busyId === product.id}
                              onClick={() =>
                                void toggleProduct(product, current)
                              }
                            >
                              {busyId === product.id
                                ? 'Сохранение...'
                                : active
                                  ? 'Отключить'
                                  : canAssign
                                    ? 'Активировать'
                                    : 'Недоступно'}
                            </button>
                          ) : (
                            <button
                              className="assortment-enable"
                              type="button"
                              disabled={
                                busyId === product.id || !canAssign
                              }
                              onClick={() =>
                                void toggleProduct(product, undefined)
                              }
                            >
                              {busyId === product.id
                                ? 'Сохранение...'
                                : canAssign
                                  ? 'Назначить'
                                  : 'Недоступно'}
                            </button>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}

          <p className="assortment-hint">
            Назначение блюда не создаёт порции. Количество приготовленных
            порций оператор кухни задаёт отдельно в разделе «Комплектация».
            Блюда с отключённой доступностью в каталоге нельзя назначить
            или повторно активировать.
          </p>
        </>
      )}
    </section>
  );
}
