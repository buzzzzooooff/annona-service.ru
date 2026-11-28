
import { useEffect, useState, type FormEvent } from 'react';
import type { AxiosError } from 'axios';

import {
  getReport,
  downloadReport,
  type ReportFilters,
} from '../api/reportsApi';

import {
  getOrganizations,
  getOffices,
  getKitchens,
} from '../api/adminApi';

import type {
  Organization,
  Office,
  Kitchen,
} from '../types/admin';

import './ReportsPage.css';

type Tab = 'orders' | 'deliveries';

interface ReportSummary {
  orders_count: number;
  active_orders_count: number;
  cancelled_orders_count: number;
  all_orders_amount: string;
  active_orders_amount: string;
  cancelled_orders_amount: string;
  deliveries_count: number;
  delayed_deliveries_count: number;
}

interface OrderRow {
  id: number;
  date: string;
  employee: string;
  organization: string;
  office: string;
  status: string;
  amount: string;
}

interface DeliveryRow {
  id: number;
  date: string;
  organization: string;
  office: string;
  kitchen: string;
  status: string;
  packages_count: number;
  courier: string;
}

interface GroupRow {
  id: number;
  name: string;
  orders_count: number;
  active_orders_count: number;
  cancelled_orders_count: number;
  all_orders_amount: string;
  active_orders_amount: string;
  cancelled_orders_amount: string;
}

interface KitchenRow {
  id: number;
  name: string;
  deliveries_count: number;
  packages_count: number;
  delayed_count: number;
}

interface StatusRow {
  status: string;
  orders_count?: number;
  deliveries_count?: number;
  amount?: string;
}

interface ReportData {
  filters: ReportFilters;
  summary: ReportSummary;
  status_breakdown: StatusRow[];
  delivery_status_breakdown: StatusRow[];
  organizations: GroupRow[];
  offices: GroupRow[];
  kitchens: KitchenRow[];
  orders: OrderRow[];
  deliveries: DeliveryRow[];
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

function localDate(date: Date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');

  return `${year}-${month}-${day}`;
}

function getInitialFilters(): ReportFilters {
  const today = new Date();

  return {
    date_from: localDate(
      new Date(today.getFullYear(), today.getMonth(), 1),
    ),
    date_to: localDate(today),
  };
}

function errorMessage(error: unknown) {
  const data = (error as AxiosError<Record<string, unknown>>).response?.data;

  if (data?.detail) return String(data.detail);

  if (data && typeof data === 'object' && !(data instanceof Blob)) {
    return Object.entries(data)
      .map(([field, messages]) => {
        const message = Array.isArray(messages)
          ? messages.join(', ')
          : String(messages);

        return `${field}: ${message}`;
      })
      .join('\n');
  }

  return 'Не удалось загрузить отчёт. Проверь соединение с сервером.';
}

function money(value: string | number | undefined) {
  return `${Number(value ?? 0).toLocaleString('ru-RU', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })} ₽`;
}

function statusLabel(status: string) {
  const labels: Record<string, string> = {
    new: 'Новый',
    pending: 'Ожидает',
    confirmed: 'Подтверждён',
    preparing: 'Готовится',
    ready: 'Готов',
    completed: 'Выполнен',
    delivered: 'Доставлен',
    cancelled: 'Отменён',
    delayed: 'Задержан',
    in_progress: 'В процессе',
  };

  return labels[status] ?? status;
}

function StatusBadge({ status }: { status: string }) {
  const type =
    status === 'cancelled'
      ? 'danger'
      : status === 'delayed'
        ? 'warning'
        : status === 'completed' || status === 'delivered'
          ? 'success'
          : 'neutral';

  return (
    <span className={`report-status ${type}`}>
      {statusLabel(status)}
    </span>
  );
}

export default function ReportsPage() {
  const [filters, setFilters] = useState<ReportFilters>(
    getInitialFilters,
  );

  const [report, setReport] = useState<ReportData | null>(null);
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [offices, setOffices] = useState<Office[]>([]);
  const [kitchens, setKitchens] = useState<Kitchen[]>([]);

  const [tab, setTab] = useState<Tab>('orders');
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState('');

  async function loadReferenceData() {
    try {
      const [organizationData, officeData, kitchenData] =
        await Promise.all([
          getOrganizations(),
          getOffices(),
          getKitchens(),
        ]);

      setOrganizations(asList<Organization>(organizationData));
      setOffices(asList<Office>(officeData));
      setKitchens(asList<Kitchen>(kitchenData));
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  async function loadReport(event?: FormEvent) {
    event?.preventDefault();

    setLoading(true);
    setError('');

    try {
      const data = await getReport(filters);
      setReport(data as ReportData);
    } catch (err) {
      setError(errorMessage(err));
      setReport(null);
    } finally {
      setLoading(false);
    }
  }

  async function handleExport(format: 'excel' | 'pdf') {
    setExporting(true);
    setError('');

    try {
      await downloadReport(format, filters);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setExporting(false);
    }
  }

  useEffect(() => {
    void loadReferenceData();
    void loadReport();
  }, []);

  const filteredOffices = offices.filter(
    (office) =>
      !filters.organization_id ||
      String(office.organization) === filters.organization_id,
  );

  const summary = report?.summary;

  return (
    <section className="reports-page">
      <div className="reports-heading">
        <div>
          <span className="eyebrow">FOODOFFICE</span>
          <h1>Отчёты</h1>
          <p>
            Аналитика заказов, доставок и финансовых показателей.
          </p>
        </div>

        <div className="reports-export">
          <button
            className="report-button secondary"
            type="button"
            disabled={exporting || loading || !report}
            onClick={() => void handleExport('excel')}
          >
            {exporting ? 'Подготовка...' : 'Экспорт Excel'}
          </button>

          <button
            className="report-button"
            type="button"
            disabled={exporting || loading || !report}
            onClick={() => void handleExport('pdf')}
          >
            Экспорт PDF
          </button>
        </div>
      </div>

      <form className="reports-filters" onSubmit={loadReport}>
        <div className="reports-filter-grid">
          <label>
            Дата с
            <input
              type="date"
              value={filters.date_from}
              onChange={(event) =>
                setFilters({
                  ...filters,
                  date_from: event.target.value,
                })
              }
              required
            />
          </label>

          <label>
            Дата по
            <input
              type="date"
              value={filters.date_to}
              onChange={(event) =>
                setFilters({
                  ...filters,
                  date_to: event.target.value,
                })
              }
              required
            />
          </label>

          <label>
            Организация
            <select
              value={filters.organization_id ?? ''}
              onChange={(event) =>
                setFilters({
                  ...filters,
                  organization_id: event.target.value,
                  office_id: '',
                })
              }
            >
              <option value="">Все организации</option>
              {organizations.map((organization) => (
                <option
                  value={organization.id}
                  key={organization.id}
                >
                  {organization.name}
                </option>
              ))}
            </select>
          </label>

          <label>
            Офис
            <select
              value={filters.office_id ?? ''}
              onChange={(event) =>
                setFilters({
                  ...filters,
                  office_id: event.target.value,
                })
              }
            >
              <option value="">Все офисы</option>
              {filteredOffices.map((office) => (
                <option value={office.id} key={office.id}>
                  {office.name}
                </option>
              ))}
            </select>
          </label>

          <label>
            Кухня
            <select
              value={filters.kitchen_id ?? ''}
              onChange={(event) =>
                setFilters({
                  ...filters,
                  kitchen_id: event.target.value,
                })
              }
            >
              <option value="">Все кухни</option>
              {kitchens.map((kitchen) => (
                <option value={kitchen.id} key={kitchen.id}>
                  {kitchen.name}
                </option>
              ))}
            </select>
          </label>
        </div>

        <div className="reports-filter-actions">
          <button
            className="report-button"
            type="submit"
            disabled={loading}
          >
            {loading ? 'Формирование...' : 'Сформировать отчёт'}
          </button>

          <button
            className="report-button secondary"
            type="button"
            onClick={() => setFilters(getInitialFilters())}
          >
            Сбросить фильтры
          </button>
        </div>
      </form>

      {error && <div className="reports-error">{error}</div>}

      {loading && (
        <div className="reports-empty">Формируем отчёт...</div>
      )}

      {!loading && report && (
        <>
          <div className="reports-period">
            Период отчёта: {report.filters.date_from} —{' '}
            {report.filters.date_to}
          </div>

          <div className="reports-metrics">
            <article className="report-metric">
              <span>Всего заказов</span>
              <strong>{summary?.orders_count ?? 0}</strong>
              <small>
                Активных: {summary?.active_orders_count ?? 0}
              </small>
            </article>

            <article className="report-metric">
              <span>Сумма заказов</span>
              <strong>{money(summary?.all_orders_amount)}</strong>
              <small>
                Активные: {money(summary?.active_orders_amount)}
              </small>
            </article>

            <article className="report-metric">
              <span>Отменённые заказы</span>
              <strong>{summary?.cancelled_orders_count ?? 0}</strong>
              <small>
                Сумма: {money(summary?.cancelled_orders_amount)}
              </small>
            </article>

            <article className="report-metric">
              <span>Всего доставок</span>
              <strong>{summary?.deliveries_count ?? 0}</strong>
              <small>
                Задержанных: {summary?.delayed_deliveries_count ?? 0}
              </small>
            </article>
          </div>

          <div className="reports-panel">
            <h2>Сводка по организациям</h2>

            <div className="reports-table-wrap">
              <table className="reports-table">
                <thead>
                  <tr>
                    <th>Организация</th>
                    <th>Заказы</th>
                    <th>Активные</th>
                    <th>Отменённые</th>
                    <th>Общая сумма</th>
                  </tr>
                </thead>
                <tbody>
                  {report.organizations.map((item) => (
                    <tr key={item.id}>
                      <td>{item.name}</td>
                      <td>{item.orders_count}</td>
                      <td>{item.active_orders_count}</td>
                      <td>{item.cancelled_orders_count}</td>
                      <td>{money(item.all_orders_amount)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>

              {report.organizations.length === 0 && (
                <div className="reports-empty">
                  Нет данных по организациям за выбранный период.
                </div>
              )}
            </div>
          </div>

          <div className="reports-panel">
            <h2>Сводка по офисам</h2>

            <div className="reports-table-wrap">
              <table className="reports-table">
                <thead>
                  <tr>
                    <th>Офис</th>
                    <th>Заказы</th>
                    <th>Активные</th>
                    <th>Отменённые</th>
                    <th>Общая сумма</th>
                  </tr>
                </thead>
                <tbody>
                  {report.offices.map((item) => (
                    <tr key={item.id}>
                      <td>{item.name}</td>
                      <td>{item.orders_count}</td>
                      <td>{item.active_orders_count}</td>
                      <td>{item.cancelled_orders_count}</td>
                      <td>{money(item.all_orders_amount)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>

              {report.offices.length === 0 && (
                <div className="reports-empty">
                  Нет данных по офисам за выбранный период.
                </div>
              )}
            </div>
          </div>

          <div className="reports-panel">
            <h2>Статистика доставок по кухням</h2>

            <div className="reports-table-wrap">
              <table className="reports-table">
                <thead>
                  <tr>
                    <th>Кухня</th>
                    <th>Доставки</th>
                    <th>Пакеты</th>
                    <th>Задержанные</th>
                  </tr>
                </thead>
                <tbody>
                  {report.kitchens.map((item) => (
                    <tr key={item.id}>
                      <td>{item.name}</td>
                      <td>{item.deliveries_count}</td>
                      <td>{item.packages_count}</td>
                      <td>{item.delayed_count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>

              {report.kitchens.length === 0 && (
                <div className="reports-empty">
                  Нет данных по кухням за выбранный период.
                </div>
              )}
            </div>
          </div>

          <div className="reports-panel">
            <div className="reports-tabs">
              <button
                type="button"
                className={tab === 'orders' ? 'active' : ''}
                onClick={() => setTab('orders')}
              >
                Заказы ({report.orders.length})
              </button>

              <button
                type="button"
                className={tab === 'deliveries' ? 'active' : ''}
                onClick={() => setTab('deliveries')}
              >
                Доставки ({report.deliveries.length})
              </button>
            </div>

            {tab === 'orders' && (
              <div className="reports-table-wrap">
                <table className="reports-table">
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Дата</th>
                      <th>Сотрудник</th>
                      <th>Организация</th>
                      <th>Офис</th>
                      <th>Статус</th>
                      <th>Сумма</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.orders.map((order) => (
                      <tr key={order.id}>
                        <td>#{order.id}</td>
                        <td>{order.date}</td>
                        <td>{order.employee}</td>
                        <td>{order.organization}</td>
                        <td>{order.office}</td>
                        <td>
                          <StatusBadge status={order.status} />
                        </td>
                        <td>{money(order.amount)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>

                {report.orders.length === 0 && (
                  <div className="reports-empty">
                    Заказов за выбранный период нет.
                  </div>
                )}
              </div>
            )}

            {tab === 'deliveries' && (
              <div className="reports-table-wrap">
                <table className="reports-table">
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Дата</th>
                      <th>Организация</th>
                      <th>Офис</th>
                      <th>Кухня</th>
                      <th>Статус</th>
                      <th>Пакеты</th>
                      <th>Курьер</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.deliveries.map((delivery) => (
                      <tr key={delivery.id}>
                        <td>#{delivery.id}</td>
                        <td>{delivery.date}</td>
                        <td>{delivery.organization}</td>
                        <td>{delivery.office}</td>
                        <td>{delivery.kitchen}</td>
                        <td>
                          <StatusBadge status={delivery.status} />
                        </td>
                        <td>{delivery.packages_count}</td>
                        <td>{delivery.courier || '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>

                {report.deliveries.length === 0 && (
                  <div className="reports-empty">
                    Доставок за выбранный период нет.
                  </div>
                )}
              </div>
            )}
          </div>
        </>
      )}
    </section>
  );
}
