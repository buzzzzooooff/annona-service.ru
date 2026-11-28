
import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { useLocation } from 'react-router-dom';
import type { AxiosError } from 'axios';
import {
  getOrganizations,
  getOffices,
  getKitchens,
  getEmployees,
  getOperators,
  createOrganization,
  updateOrganization,
  createOffice,
  updateOffice,
  createKitchen,
  updateKitchen,
  createEmployee,
  updateEmployee,
  createOperator,
  updateOperator,
} from '../api/adminApi';
import type {
  AdminSection,
  Organization,
  Office,
  Kitchen,
  Employee,
  KitchenOperator,
} from '../types/admin';
import './AdminPage.css';
import KitchenAssortmentPanel from './KitchenAssortmentPanel';

type AdminRecord =
  | Organization
  | Office
  | Kitchen
  | Employee
  | KitchenOperator;

type Field = {
  name: string;
  label: string;
  type?: 'text' | 'email' | 'password' | 'select' | 'multiselect';
  required?: boolean;
  options?: { value: string | number; label: string }[];
};

const emptyForms: Record<AdminSection, Record<string, any>> = {
  organizations: {
    name: '',
    legal_name: '',
    inn: '',
    is_active: true,
  },
  offices: {
    organization: '',
    name: '',
    city: '',
    address: '',
    timezone: 'Europe/Moscow',
    is_active: true,
  },
  kitchens: {
    name: '',
    city: '',
    address: '',
    is_active: true,
    organizations: [],
  },
  employees: {
    username: '',
    email: '',
    password: '',
    first_name: '',
    last_name: '',
    organization: '',
    office: '',
    employee_number: '',
    phone: '',
  },
  operators: {
    username: '',
    email: '',
    password: '',
    first_name: '',
    last_name: '',
    kitchen: '',
    access_level: 'regular',
    phone: '',
  },
};

const sectionTitles: Record<AdminSection, string> = {
  organizations: 'Организации',
  offices: 'Офисы',
  kitchens: 'Кухни',
  employees: 'Сотрудники',
  operators: 'Операторы кухни',
};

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

function getErrorMessage(error: unknown): string {
  const axiosError = error as AxiosError<any>;
  const data = axiosError.response?.data;

  if (data?.detail) return data.detail;
  if (data?.non_field_errors) return data.non_field_errors.join(' ');

  if (data && typeof data === 'object') {
    return Object.entries(data)
      .map(([field, messages]) => {
        const message = Array.isArray(messages)
          ? messages.join(', ')
          : String(messages);
        return `${field}: ${message}`;
      })
      .join('\n');
  }

  return 'Не удалось выполнить операцию. Проверьте соединение с сервером.';
}

export default function AdminPage() {
  const location = useLocation();

  const section = (
    location.pathname.split('/')[1] || 'organizations'
  ) as AdminSection;

  const [rows, setRows] = useState<AdminRecord[]>([]);
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [offices, setOffices] = useState<Office[]>([]);
  const [kitchens, setKitchens] = useState<Kitchen[]>([]);
  const [form, setForm] = useState<Record<string, any>>({});
  const [editingId, setEditingId] = useState<number | null>(null);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const fields = useMemo<Field[]>(() => {
    if (section === 'organizations') {
      return [
        { name: 'name', label: 'Название организации', required: true },
        { name: 'legal_name', label: 'Юридическое название' },
        { name: 'inn', label: 'ИНН' },
      ];
    }

    if (section === 'offices') {
      return [
        {
          name: 'organization',
          label: 'Организация',
          type: 'select',
          required: true,
          options: organizations.map((item) => ({
            value: item.id,
            label: item.name,
          })),
        },
        { name: 'name', label: 'Название офиса', required: true },
        { name: 'city', label: 'Город', required: true },
        { name: 'address', label: 'Адрес', required: true },
        { name: 'timezone', label: 'Часовой пояс', required: true },
      ];
    }

    if (section === 'kitchens') {
      return [
        { name: 'name', label: 'Название кухни', required: true },
        { name: 'city', label: 'Город', required: true },
        { name: 'address', label: 'Адрес', required: true },
        {
          name: 'organizations',
          label: 'Обслуживаемые организации',
          type: 'multiselect',
          options: organizations.map((item) => ({
            value: item.id,
            label: item.name,
          })),
        },
      ];
    }

    if (section === 'employees') {
      const result: Field[] = [];

      if (!editingId) {
        result.push(
          { name: 'username', label: 'Логин', required: true },
          { name: 'email', label: 'Электронная почта', type: 'email', required: true },
          { name: 'password', label: 'Временный пароль', type: 'password', required: true },
          { name: 'first_name', label: 'Имя' },
          { name: 'last_name', label: 'Фамилия' },
        );
      }

      result.push(
        {
          name: 'organization',
          label: 'Организация',
          type: 'select',
          required: true,
          options: organizations.map((item) => ({
            value: item.id,
            label: item.name,
          })),
        },
        {
          name: 'office',
          label: 'Офис',
          type: 'select',
          required: true,
          options: offices
            .filter(
              (office) =>
                !form.organization ||
                office.organization === Number(form.organization),
            )
            .map((office) => ({
              value: office.id,
              label: `${office.name} — ${office.city}`,
            })),
        },
        { name: 'employee_number', label: 'Табельный номер', required: true },
        { name: 'phone', label: 'Телефон' },
      );

      return result;
    }

    const result: Field[] = [];

    if (!editingId) {
      result.push(
        { name: 'username', label: 'Логин', required: true },
        { name: 'email', label: 'Электронная почта', type: 'email', required: true },
        { name: 'password', label: 'Временный пароль', type: 'password', required: true },
        { name: 'first_name', label: 'Имя' },
        { name: 'last_name', label: 'Фамилия' },
      );
    }

    result.push(
      {
        name: 'kitchen',
        label: 'Кухня',
        type: 'select',
        required: true,
        options: kitchens.map((item) => ({
          value: item.id,
          label: `${item.name} — ${item.city}`,
        })),
      },
      {
        name: 'access_level',
        label: 'Уровень доступа',
        type: 'select',
        required: true,
        options: [
          { value: 'regular', label: 'Обычный оператор' },
          { value: 'senior', label: 'Старший оператор' },
        ],
      },
      { name: 'phone', label: 'Телефон' },
    );

    return result;
  }, [section, organizations, offices, kitchens, editingId, form.organization]);

  async function loadData() {
    setLoading(true);
    setError('');

    try {
      const [orgData, officeData, kitchenData] = await Promise.all([
        getOrganizations(),
        getOffices(),
        getKitchens(),
      ]);

      const orgList = asList<Organization>(orgData);
      const officeList = asList<Office>(officeData);
      const kitchenList = asList<Kitchen>(kitchenData);

      setOrganizations(orgList);
      setOffices(officeList);
      setKitchens(kitchenList);

      let data: unknown;

      switch (section) {
        case 'organizations':
          data = orgData;
          break;
        case 'offices':
          data = officeData;
          break;
        case 'kitchens':
          data = kitchenData;
          break;
        case 'employees':
          data = await getEmployees();
          break;
        case 'operators':
          data = await getOperators();
          break;
        default:
          data = [];
      }

      setRows(asList<AdminRecord>(data));
    } catch (loadError) {
      setError(getErrorMessage(loadError));
      setRows([]);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    setForm({ ...emptyForms[section] });
    setEditingId(null);
    setSearch('');
    void loadData();
  }, [section]);

  function changeField(name: string, value: any) {
    setForm((current) => {
      const next = { ...current, [name]: value };

      if (name === 'organization' && section === 'employees') {
        next.office = '';
      }

      return next;
    });
  }

  function startEditing(row: AdminRecord) {
    const record = row as any;
    const next = { ...emptyForms[section], ...record };

    if (section === 'employees' || section === 'operators') {
      delete next.password;
      delete next.first_name;
      delete next.last_name;
    }

    if (section === 'offices') {
      next.organization = String(record.organization);
    }

    if (section === 'employees') {
      next.organization = String(record.organization);
      next.office = String(record.office);
    }

    if (section === 'operators') {
      next.kitchen = String(record.kitchen);
    }

    if (section === 'kitchens') {
      next.organizations = record.organizations || [];
    }

    setForm(next);
    setEditingId(record.id);
    setError('');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  function cancelEditing() {
    setEditingId(null);
    setForm({ ...emptyForms[section] });
    setError('');
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError('');

    const payload: Record<string, any> = { ...form };

    if (section === 'offices' || section === 'employees') {
      payload.organization = Number(payload.organization);
    }

    if (section === 'employees') {
      payload.office = Number(payload.office);
    }

    if (section === 'operators') {
      payload.kitchen = Number(payload.kitchen);
    }

    if (section === 'kitchens') {
      payload.organizations = (payload.organizations || []).map(Number);
    }

    try {
      if (section === 'organizations') {
        if (editingId) await updateOrganization(editingId, payload);
        else await createOrganization(payload);
      } else if (section === 'offices') {
        if (editingId) await updateOffice(editingId, payload);
        else await createOffice(payload);
      } else if (section === 'kitchens') {
        if (editingId) await updateKitchen(editingId, payload);
        else await createKitchen(payload);
      } else if (section === 'employees') {
        if (editingId) await updateEmployee(editingId, payload);
        else await createEmployee(payload);
      } else {
        if (editingId) await updateOperator(editingId, payload);
        else await createOperator(payload);
      }

      cancelEditing();
      await loadData();
    } catch (saveError) {
      setError(getErrorMessage(saveError));
    } finally {
      setSaving(false);
    }
  }

  const filteredRows = rows.filter((row) =>
    Object.values(row as any)
      .join(' ')
      .toLowerCase()
      .includes(search.toLowerCase()),
  );

  function getRowName(row: AdminRecord): string {
    const item = row as any;

    if (section === 'organizations') return item.name;
    if (section === 'offices') return item.name;
    if (section === 'kitchens') return item.name;

    if (section === 'employees' || section === 'operators') {
      return [item.username, item.email].filter(Boolean).join(' — ');
    }

    return String(item.id);
  }

  function getRowDetails(row: AdminRecord): string {
    const item = row as any;

    if (section === 'organizations') {
      return [item.legal_name, item.inn && `ИНН: ${item.inn}`]
        .filter(Boolean)
        .join(' · ');
    }

    if (section === 'offices') {
      return [
        item.organization_name ||
          organizations.find((org) => org.id === item.organization)?.name,
        item.city,
        item.address,
      ]
        .filter(Boolean)
        .join(' · ');
    }

    if (section === 'kitchens') {
      const names = (item.organizations || [])
        .map(
          (id: number) => organizations.find((org) => org.id === id)?.name,
        )
        .filter(Boolean);

      return [item.city, item.address, names.join(', ')]
        .filter(Boolean)
        .join(' · ');
    }

    if (section === 'employees') {
      const organization = organizations.find(
        (org) => org.id === item.organization,
      );
      const office = offices.find((entry) => entry.id === item.office);

      return [
        organization?.name,
        office?.name,
        item.employee_number && `Табельный № ${item.employee_number}`,
        item.phone,
      ]
        .filter(Boolean)
        .join(' · ');
    }

    const kitchen = kitchens.find((entry) => entry.id === item.kitchen);

    return [
      kitchen?.name || item.kitchen_name,
      item.access_level === 'senior'
        ? 'Старший оператор'
        : 'Обычный оператор',
      item.phone,
    ]
      .filter(Boolean)
      .join(' · ');
  }

  return (
    <div className="admin-page">
      <div className="admin-page-header">
        <div>
          <h1>{sectionTitles[section] || 'Администрирование'}</h1>
          <p>Управление данными сервиса питания</p>
        </div>

        <button
          className="admin-primary-button"
          type="button"
          onClick={() => {
            cancelEditing();
            document
              .getElementById('admin-form')
              ?.scrollIntoView({ behavior: 'smooth' });
          }}
        >
          + Добавить
        </button>
      </div>

      {error && <div className="admin-alert">{error}</div>}

      <form id="admin-form" className="admin-form" onSubmit={handleSubmit}>
        <h2>
          {editingId ? 'Редактирование записи' : 'Создание записи'}
        </h2>

        <div className="admin-form-grid">
          {fields.map((field) => (
            <label className="admin-field" key={field.name}>
              <span>{field.label}</span>

              {field.type === 'select' ? (
                <select
                  value={form[field.name] ?? ''}
                  required={field.required}
                  onChange={(event) =>
                    changeField(field.name, event.target.value)
                  }
                >
                  <option value="">Выберите значение</option>
                  {(field.options || []).map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
              ) : field.type === 'multiselect' ? (
                <select
                  multiple
                  value={(form[field.name] || []).map(String)}
                  onChange={(event) =>
                    changeField(
                      field.name,
                      Array.from(
                        event.target.selectedOptions,
                        (option) => Number(option.value),
                      ),
                    )
                  }
                >
                  {(field.options || []).map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
              ) : (
                <input
                  type={field.type || 'text'}
                  value={form[field.name] ?? ''}
                  required={field.required}
                  onChange={(event) =>
                    changeField(field.name, event.target.value)
                  }
                />
              )}
            </label>
          ))}

          {['organizations', 'offices', 'kitchens'].includes(section) && (
            <label className="admin-checkbox">
              <input
                type="checkbox"
                checked={Boolean(form.is_active)}
                onChange={(event) =>
                  changeField('is_active', event.target.checked)
                }
              />
              <span>Активна</span>
            </label>
          )}
        </div>

        {section === 'kitchens' && (
          <p className="admin-hint">
            Для выбора нескольких организаций удерживайте Cmd (Mac) или Ctrl
            (Windows) при нажатии.
          </p>
        )}

        <div className="admin-form-actions">
          <button
            className="admin-primary-button"
            type="submit"
            disabled={saving}
          >
            {saving
              ? 'Сохранение...'
              : editingId
                ? 'Сохранить изменения'
                : 'Создать'}
          </button>

          {editingId && (
            <button
              className="admin-secondary-button"
              type="button"
              onClick={cancelEditing}
            >
              Отмена
            </button>
          )}
        </div>
      </form>

      {section === 'kitchens' && (
        <KitchenAssortmentPanel
          kitchens={kitchens}
          organizations={organizations}
        />
      )}

      <div className="admin-list-header">
        <h2>Список</h2>
        <input
          className="admin-search"
          type="search"
          placeholder="Поиск..."
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </div>

      {loading ? (
        <div className="admin-empty">Загрузка...</div>
      ) : filteredRows.length === 0 ? (
        <div className="admin-empty">
          {search ? 'Ничего не найдено' : 'Записей пока нет'}
        </div>
      ) : (
        <div className="admin-table-wrap">
          <table className="admin-table">
            <thead>
              <tr>
                <th>Название / пользователь</th>
                <th>Дополнительная информация</th>
                <th>Статус</th>
                <th>Действия</th>
              </tr>
            </thead>
            <tbody>
              {filteredRows.map((row) => {
                const item = row as any;
                const active = item.is_active !== false;

                return (
                  <tr key={item.id}>
                    <td>
                      <strong>{getRowName(row)}</strong>
                    </td>
                    <td>{getRowDetails(row) || '—'}</td>
                    <td>
                      {section === 'employees' || section === 'operators' ? (
                        <span className="admin-status active">Активен</span>
                      ) : (
                        <span
                          className={`admin-status ${
                            active ? 'active' : 'inactive'
                          }`}
                        >
                          {active ? 'Активна' : 'Неактивна'}
                        </span>
                      )}
                    </td>
                    <td>
                      <button
                        className="admin-edit-button"
                        type="button"
                        onClick={() => startEditing(row)}
                      >
                        Изменить
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
