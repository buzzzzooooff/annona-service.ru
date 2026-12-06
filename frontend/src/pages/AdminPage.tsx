
import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { useLocation } from 'react-router-dom';
import { api, getApiErrorMessage } from '../api';
import { officeTimezoneOptions, timezoneForOfficeCity } from '../officeTimezones';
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

type AdminRecord =
  | Organization
  | Office
  | Kitchen
  | Employee
  | KitchenOperator;

type Field = {
  name: string;
  label: string;
  type?: 'text' | 'email' | 'tel' | 'password' | 'select' | 'multiselect';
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
    kitchen: '',
    name: '',
    city: '',
    address: '',
    timezone: '',
    is_active: true,
  },
  kitchens: {
    name: '',
    city: '',
    address: '',
    is_active: true,
    offices: [],
  },
  employees: {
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
    role: 'operator',
    email: '',
    password: '',
    first_name: '',
    last_name: '',
    kitchen: '',
    phone: '',
  },
};

const sectionTitles: Record<AdminSection, string> = {
  organizations: 'Организации',
  offices: 'Офисы',
  kitchens: 'Кухни',
  employees: 'Сотрудники',
  operators: 'Команда кухни',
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

function generatePassword() {
  const bytes = crypto.getRandomValues(new Uint8Array(12));
  return 'Aa7!' + Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('');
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
  const [kitchenFilter, setKitchenFilter] = useState('');
  const [rowFilter, setRowFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [temporaryPassword, setTemporaryPassword] = useState('');
  const [resetBusy, setResetBusy] = useState(false);
  const [employeePassword, setEmployeePassword] = useState<{ is_first_login: boolean; temporary_password: string | null }>();
  const [employeePasswordError, setEmployeePasswordError] = useState(false);
  useEffect(() => {
    setEmployeePassword(undefined);
    setEmployeePasswordError(false);
    if (section !== 'employees' || !editingId) return;
    let active = true;
    api.get(`/employees/${editingId}/`).then(({ data }) => {
      if (active) setEmployeePassword(data);
    }).catch(() => { if (active) setEmployeePasswordError(true); });
    return () => { active = false; };
  }, [section, editingId]);
  const [issuedPassword, setIssuedPassword] = useState<{ password: string; label: string } | null>(null);
  const [employeeSearch, setEmployeeSearch] = useState('');
  const [invitation, setInvitation] = useState<{ status: string; message: string }>();
  const [sendingInvitation, setSendingInvitation] = useState(false);

  async function resendInvitation() {
    if (!editingId || sendingInvitation) return;
    setSendingInvitation(true);
    setInvitation(undefined);
    try {
      const { data } = await api.post(`/employees/${editingId}/invitation/`);
      setInvitation(data);
    } catch (failure) {
      setInvitation({ status: 'failed', message: getApiErrorMessage(failure, 'Не удалось отправить приглашение.') });
    } finally { setSendingInvitation(false); }
  }
  const [createdLogin, setCreatedLogin] = useState('');
  const [showDraftPassword, setShowDraftPassword] = useState(false);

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
        {
          name: 'kitchen',
          label: 'Кухня',
          type: 'select',
          required: true,
          options: kitchens.map((kitchen) => ({
              value: kitchen.id,
              label: `${kitchen.name} — ${kitchen.city}`,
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
          name: 'offices',
          label: 'Обслуживаемые офисы',
          type: 'multiselect',
          options: offices.map((item) => ({
            value: item.id,
            label: [item.organization_name, item.name, item.kitchen_name].filter(Boolean).join(' · '),
          })),
        },
      ];
    }

    if (section === 'employees') {
      const result: Field[] = [
        { name: 'email', label: 'Электронная почта', type: 'email' },
      ];

      if (editingId) result.push({ name: 'username', label: 'Логин', required: true });

      if (!editingId) {
        result.push(
          { name: 'password', label: 'Временный пароль', type: 'password', required: true },
          { name: 'first_name', label: 'Имя', required: true },
          { name: 'last_name', label: 'Фамилия', required: true },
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
        { name: 'employee_number', label: 'Номер карты клиента', required: true },
        { name: 'phone', label: 'Телефон', type: 'tel', required: true },
      );

      return result;
    }

    const result: Field[] = [];
    if (editingId) result.push({ name: 'username', label: 'Логин', required: true });

    if (!editingId) {
      result.push(
        { name: 'email', label: 'Электронная почта', type: 'email', required: true },
        { name: 'password', label: 'Пароль', type: 'password', required: true },
        { name: 'first_name', label: 'Имя', required: true },
        { name: 'last_name', label: 'Фамилия', required: true },
      );
    }

    if (!editingId) {
      result.push({
        name: 'role', label: 'Должность', type: 'select', required: true,
        options: [
          { value: 'operator', label: 'Оператор кухни' },
          { value: 'manager', label: 'Заведующий офисом' },
        ],
      });
    }
    const manager = form.role === 'manager';
    result.push({
      name: manager ? 'office' : 'kitchen',
      label: manager ? 'Офис' : 'Кухня',
      type: 'select',
      required: true,
      options: manager
        ? offices.filter((office) => office.kitchen && office.is_active).map((office) => ({
            value: office.id, label: [office.organization_name, office.name].filter(Boolean).join(' — '),
          }))
        : kitchens.map((kitchen) => ({ value: kitchen.id, label: `${kitchen.name} — ${kitchen.city}` })),
    }, { name: 'phone', label: 'Телефон', type: 'tel', required: !editingId });

    return result;
  }, [section, organizations, offices, kitchens, editingId, form.organization, form.role]);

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
      setError(getApiErrorMessage(loadError, 'Не удалось загрузить список.'));
      setRows([]);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    setForm({ ...emptyForms[section] });
    setEditingId(null);
    setTemporaryPassword('');
    setIssuedPassword(null);
    setCreatedLogin('');
    setShowDraftPassword(false);
    setRowFilter('');
    setEmployeeSearch('');
    setInvitation(undefined);
    void loadData();
  }, [section]);

  function changeField(name: string, value: any) {
    setForm((current) => {
      const next = { ...current, [name]: value };

      if (name === 'organization' && section === 'employees') {
        next.office = '';
      }

      if (name === 'organization' && section === 'offices') {
        next.kitchen = '';
      }

      if (name === 'city' && section === 'offices') {
        const previousZone = timezoneForOfficeCity(current.city ?? '');
        if (!current.timezone || current.timezone === previousZone) {
          next.timezone = timezoneForOfficeCity(value) ?? '';
        }
      }

      return next;
    });
  }

  function startEditing(row: AdminRecord) {
    setInvitation(undefined);
    const record = row as any;
    const next = { ...emptyForms[section], ...record };

    if (section === 'employees' || section === 'operators') {
      delete next.password;

    }

    if (section === 'offices') {
      next.organization = String(record.organization);
      next.kitchen = record.kitchen ? String(record.kitchen) : '';
    }

    if (section === 'employees') {
      next.organization = String(record.organization);
      next.office = String(record.office);
    }

    if (section === 'operators') {
      next.kitchen = String(record.kitchen);
    }

    if (section === 'kitchens') {
      next.offices = record.offices || [];
    }

    setForm(next);
    setEditingId(record.id);
    setTemporaryPassword('');
    setIssuedPassword(null);
    setCreatedLogin('');
    setShowDraftPassword(false);
    setError('');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  function cancelEditing() {
    setTemporaryPassword('');
    setIssuedPassword(null);
    setCreatedLogin('');
    setShowDraftPassword(false);
    setEditingId(null);
    setForm({ ...emptyForms[section] });
    setError('');
  }

  async function resetAccountPassword() {
    if (!editingId || !form.user || temporaryPassword.length < 8) return;
    setResetBusy(true);
    setIssuedPassword(null);
    setCreatedLogin('');
    setShowDraftPassword(false);
    setError('');
    try {
      await api.post(`/auth/users/${form.user}/reset-password/`, { new_password: temporaryPassword });
      if (section === 'employees') setEmployeePassword({ is_first_login: true, temporary_password: temporaryPassword });
      setTemporaryPassword('');
      setIssuedPassword({
        password: temporaryPassword, label: section === 'employees' ? 'Новый временный пароль' : 'Новый пароль',
      });
    } catch (failure) {
      setError(getApiErrorMessage(failure, 'Не удалось установить пароль.'));
    } finally {
      setResetBusy(false);
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError('');

    const payload: Record<string, any> = { ...form };

    if (section === 'offices' || section === 'employees') {
      payload.organization = Number(payload.organization);
    }

    if (section === 'offices') {
      payload.kitchen = Number(payload.kitchen);
    }

    if (section === 'employees') {
      payload.office = Number(payload.office);
    }

    if (section === 'operators') {
      if (payload.role === 'manager') {
        payload.office = Number(payload.office);
        delete payload.kitchen;
      } else {
        payload.kitchen = Number(payload.kitchen);
        delete payload.office;
      }
      if (editingId) delete payload.role;
    }

    if (section === 'kitchens') {
      payload.offices = (payload.offices || []).map(Number);
      delete payload.organizations;
    }

    try {
      let username = '';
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
        else {
          const { data } = await createEmployee(payload);
          username = data.username;
          setInvitation(data.invitation);
        }
      } else {
        if (editingId) await updateOperator(editingId, payload);
        else username = (await createOperator(payload)).data.username;
      }

      cancelEditing();
      if (username) {
        setCreatedLogin(username);
        if (section === 'employees') {
          setIssuedPassword({ password: payload.password, label: 'Временный пароль для первого входа' });
        }
      }
      await loadData();
    } catch (saveError) {
      setError(getApiErrorMessage(saveError, 'Не удалось сохранить запись.'));
    } finally {
      setSaving(false);
    }
  }

  const isPeopleSection = section === 'employees' || section === 'operators';
  const searchTerms = employeeSearch.trim().toLocaleLowerCase('ru').split(/\s+/).filter(Boolean);
  const filteredRows = rows.filter((row) => {
    if (section === 'employees' && 'employee_number' in row) {
      const fields = [getRowName(row), row.username, row.email, row.phone,
        row.phone?.replace(/\D/g, ''), row.employee_number, getRowDetails(row)]
        .filter(Boolean).join(' ').toLocaleLowerCase('ru');
      return searchTerms.every((term) => fields.includes(term)
        || (/^[+()\d-]+$/.test(term) && fields.includes(term.replace(/\D/g, ''))));
    }
    return (!rowFilter || String(row.id) === rowFilter)
      && (section !== 'operators' || !kitchenFilter || String((row as KitchenOperator).kitchen) === kitchenFilter);
  });
  const rowGroups = section === 'operators'
    ? [
        { title: 'Операторы', rows: filteredRows.filter((row) => (row as KitchenOperator).role === 'operator') },
        { title: 'Заведующие', rows: filteredRows.filter((row) => (row as KitchenOperator).role === 'manager') },
      ]
    : [{ title: 'Список', rows: filteredRows }];

  function getRowName(row: AdminRecord): string {
    if ('username' in row) {
      return [row.first_name, row.last_name].filter(Boolean).join(' ') || ('employee_number' in row ? '—' : row.username);
    }
    return row.name;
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
        item.kitchen_name ||
          kitchens.find((kitchen) => kitchen.id === item.kitchen)?.name,
        item.city,
        item.address,
      ]
        .filter(Boolean)
        .join(' · ');
    }

    if (section === 'kitchens') {
      const names = (item.offices || [])
        .map(
          (id: number) => offices.find((office) => office.id === id)?.name,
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
        item.phone,
      ]
        .filter(Boolean)
        .join(' · ');
    }

    const kitchen = kitchens.find((entry) => entry.id === item.kitchen);

    return [
      item.role === 'manager' ? 'Заведующий офисом' : 'Оператор кухни',
      item.role === 'manager' ? offices.find((office) => office.id === item.office)?.name : (kitchen?.name || item.kitchen_name),
      item.phone,
    ]
      .filter(Boolean)
      .join(' · ');
  }

  return (
    <div className="admin-page">
      <header className="admin-page-header">
        <h1>{sectionTitles[section] || 'Администрирование'}</h1>
      </header>

      {error && <div className="admin-alert">{error}</div>}

      <form className="admin-form" onSubmit={handleSubmit}>
        <h2>
          {editingId ? `Редактирование: ${[form.first_name, form.last_name].filter(Boolean).join(' ') || form.name || form.username}` : 'Создание записи'}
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
                <span className="admin-office-checklist" role="group" aria-label="Обслуживаемые офисы">
                  {(field.options || []).map((option) => {
                    const id = Number(option.value);
                    const selected: number[] = form[field.name] || [];
                    return <label key={id}><input type="checkbox" checked={selected.includes(id)}
                      onChange={(event) => changeField(field.name, event.target.checked
                        ? [...selected, id] : selected.filter((value) => value !== id))} />{option.label}</label>;
                  })}
                </span>
              ) : field.type === 'password' ? (
                <span className="admin-password-control">
                  <input
                    type={showDraftPassword ? 'text' : 'password'}
                    autoComplete="new-password"
                    spellCheck={false}
                    value={form[field.name] ?? ''}
                    required={field.required}
                    onChange={(event) => changeField(field.name, event.target.value)}
                  />
                  <button type="button" className="admin-secondary-button" aria-label="Сгенерировать пароль" onClick={() => {
                    changeField(field.name, generatePassword());
                    setShowDraftPassword(true);
                  }}>
                    Сгенерировать
                  </button>
                </span>
              ) : (
                <input
                  type={field.type || 'text'}
                  list={field.name === 'timezone' ? 'office-timezones' : undefined}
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

        {section === 'offices' && (
          <datalist id="office-timezones">
            {officeTimezoneOptions.map(({ value, label }) => <option key={value} value={value}>{label}</option>)}
          </datalist>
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

      {invitation && <p className={invitation.status === 'sent' ? 'admin-issued-password' : 'admin-hint'}
        role="status">{invitation.message}</p>}

      {(createdLogin || issuedPassword) && (
        <section className="admin-issued-password" aria-label="Данные для входа">
          {createdLogin && <div>Логин: <strong>{createdLogin}</strong></div>}
          {issuedPassword && <div>{issuedPassword.label}: <code>{issuedPassword.password}</code></div>}
          <button type="button" className="admin-secondary-button" onClick={() => {
            setIssuedPassword(null);
            setCreatedLogin('');
          }}>
            Скрыть данные
          </button>
        </section>
      )}

      {isPeopleSection && editingId && (
        <section className="admin-form">
          <h2>Пароль</h2>
          {section === 'employees' && form.email && <button className="admin-secondary-button" type="button"
            disabled={sendingInvitation} onClick={() => void resendInvitation()}>
            {sendingInvitation ? 'Отправляем…' : 'Отправить приглашение'}
          </button>}
          {section === 'employees' && <label className="admin-field">
            <span>Временный пароль</span>
            <input readOnly value={employeePassword
              ? employeePassword.is_first_login
                ? employeePassword.temporary_password ?? 'Временный пароль недоступен. При необходимости сбросьте его.'
                : 'Сотрудник уже задал свой пароль'
              : employeePasswordError ? 'Не удалось загрузить данные о пароле' : 'Загружаем…'} />
          </label>}
          <p>{section === 'employees' ? 'Сотрудник сменит временный пароль при входе.' : 'Новый пароль начнёт действовать сразу.'}</p>
          <label className="admin-field">
            <span>{section === 'employees' ? 'Новый временный пароль' : 'Новый пароль'}</span>
            <input type="password" autoComplete="new-password" value={temporaryPassword}
              onChange={(event) => setTemporaryPassword(event.target.value)} />
          </label>
          <div className="admin-form-actions">
            <button type="button" className="admin-secondary-button" onClick={() => setTemporaryPassword(generatePassword())}>
              Сгенерировать пароль
            </button>
            <button type="button" className="admin-secondary-button" onClick={() => void resetAccountPassword()}
              disabled={resetBusy || temporaryPassword.length < 8}>
              {resetBusy ? 'Сохранение…' : 'Установить пароль'}
            </button>
          </div>
        </section>
      )}

      <div className="admin-list-header">
        {section === 'operators' && <label>Кухня <select value={kitchenFilter} onChange={(event) => { setKitchenFilter(event.target.value); setRowFilter(''); }}>
          <option value="">Все кухни</option>{kitchens.map((kitchen) => <option key={kitchen.id} value={kitchen.id}>{kitchen.name}</option>)}
        </select></label>}
        {section === 'employees' ? <label>Поиск сотрудников
          <input type="search" className="admin-search" value={employeeSearch} onChange={(event) => setEmployeeSearch(event.target.value)}
            placeholder="Имя, фамилия, почта, логин, телефон или карта" />
        </label> : <label>Запись <select value={rowFilter} onChange={(event) => setRowFilter(event.target.value)}>
          <option value="">Все записи</option>
          {rows.filter((row) => section !== 'operators' || !kitchenFilter || String((row as KitchenOperator).kitchen) === kitchenFilter)
            .map((row) => <option key={row.id} value={row.id}>{getRowName(row)}{section === 'offices' ? ` · ${getRowDetails(row)}` : ''}</option>)}
        </select></label>}
      </div>

      {loading ? (
        <div className="admin-empty">Загрузка...</div>
      ) : rowGroups.map((group) => (
        <section key={group.title} className="admin-record-group">
          <h2>{group.title} ({group.rows.length})</h2>
          {group.rows.length === 0 ? (
            <p className="admin-empty">{rowFilter || kitchenFilter || employeeSearch.trim() ? 'Ничего не найдено' : 'Записей пока нет'}</p>
          ) : (
            <div className="admin-table-wrap">
              <table className="admin-table">
                <thead>
                  <tr>
                    <th>{isPeopleSection ? 'Имя и фамилия' : 'Название'}</th>
                    {isPeopleSection && <th>{section === 'employees' ? 'Данные для входа' : 'Логин и почта'}</th>}
                    <th>Дополнительная информация</th>
                    <th>Статус</th>
                    <th>Действия</th>
                  </tr>
                </thead>
                <tbody>
                  {group.rows.map((row) => {
                    const item = row as any;
                    const active = item.is_active !== false;

                    return (
                      <tr key={item.id}>
                        <td>
                          <strong>{getRowName(row)}</strong>
                        </td>
                        {'username' in row && (
                          <td className="admin-account-cell">
                            <span>{'employee_number' in row ? row.employee_number || '—' : row.username}</span>
                            {row.email && <small>{row.email}</small>}
                            {'employee_number' in row && <small>Логин: {row.username}</small>}
                          </td>
                        )}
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
        </section>
      ))}
    </div>
  );
}
