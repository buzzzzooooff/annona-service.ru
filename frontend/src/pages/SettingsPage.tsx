import InlineConfirmation from '../components/InlineConfirmation';
import { useOfficeScope } from '../officeScope';
import DateField from '../components/DateField';
import { useAuth } from '../auth';
import { useEffect, useState, type FormEvent } from 'react';
import { api, getApiErrorMessage } from '../api';
import {
  getDailyLimits,
  createDailyLimit,
  updateDailyLimit,
  deleteDailyLimit,
  getWeeklySchedules,
  createWeeklySchedule,
  updateWeeklySchedule,
  deleteWeeklySchedule,
  getScheduleExceptions,
  createScheduleException,
  updateScheduleException,
  deleteScheduleException,
} from '../api/settingsApi';

import type {
  DailyLimit,
  WeeklySchedule,
  ScheduleException,
  OfficeOption,
} from '../types/settings';

import './SettingsPage.css';

type Tab = 'limits' | 'weekly' | 'exceptions';

const weekdays = [
  'Понедельник',
  'Вторник',
  'Среда',
  'Четверг',
  'Пятница',
  'Суббота',
  'Воскресенье',
];

const emptyWeeklyForm = {
  office: '',
  weekday: '0',
  order_open_time: '08:00',
  order_close_time: '10:00',
  planned_delivery_time: '12:00',
};

const emptyExceptionForm = {
  office: '',
  date: '',
  exception_type: 'holiday' as ScheduleException['exception_type'],
  order_open_time: '',
  order_close_time: '',
  planned_delivery_time: '',
  comment: '',
};

export default function SettingsPage() {
  const { user } = useAuth();
  const admin = user?.role === 'superadmin';
  const [activeTab, setActiveTab] = useState<Tab>(admin ? 'limits' : 'weekly');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const [offices, setOffices] = useState<OfficeOption[]>([]);
  const [limits, setLimits] = useState<DailyLimit[]>([]);
  const [weeklySchedules, setWeeklySchedules] = useState<WeeklySchedule[]>([]);
  const [exceptions, setExceptions] = useState<ScheduleException[]>([]);

  const [limitOffice, setLimitOffice] = useState('');
  const [limitAmount, setLimitAmount] = useState('');

  const [editingLimit, setEditingLimit] = useState<number | null>(null);

  const [weeklyForm, setWeeklyForm] = useState(emptyWeeklyForm);
  const [editingWeekly, setEditingWeekly] = useState<number | null>(null);

  const [exceptionForm, setExceptionForm] = useState(emptyExceptionForm);
  const [editingException, setEditingException] = useState<number | null>(null);

  const { officeId } = useOfficeScope();
  const [localFilter, setOfficeFilter] = useState<string>();
  const officeFilter = localFilter ?? officeId;
  const [confirmation, setConfirmation] = useState<{ message: string; run: () => void }>();

  async function loadData() {
    setLoading(true);
    setError('');

    try {
      const [
        officesResponse,
        limitsResponse,
        weeklyResponse,
        exceptionsResponse,
      ] = await Promise.all([
        api.get('/schedules/offices/'),
        admin ? getDailyLimits() : [],
        getWeeklySchedules(),
        getScheduleExceptions(),
      ]);

      setOffices(officesResponse.data);
      setLimits(limitsResponse);
      setWeeklySchedules(weeklyResponse);
      setExceptions(exceptionsResponse);
    } catch (error) {
      setError(getApiErrorMessage(error, 'Не удалось загрузить настройки. Проверьте подключение к серверу и права доступа.'));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadData();
  }, []);

  function getOfficeName(officeId: number) {
    const office = offices.find((item) => item.id === officeId);
    return office
      ? `${office.organization_name || ''} — ${office.name}`
      : `Офис №${officeId}`;
  }

  async function handleLimitSubmit(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setError('');

    try {
      if (editingLimit) {
        await updateDailyLimit(editingLimit, {
          office: Number(limitOffice),
          amount: limitAmount,
        });
      } else {
        await createDailyLimit({
          office: Number(limitOffice),
          amount: limitAmount,
          is_active: true,
        });
      }

      setEditingLimit(null);
      setLimitOffice('');
      setLimitAmount('');
      await loadData();
    } catch (error) {
      setError(getApiErrorMessage(error, 'Не удалось сохранить дневной лимит.'));
    } finally {
      setSaving(false);
    }
  }

  function editLimit(limit: DailyLimit) {
    setEditingLimit(limit.id);
    setLimitOffice(String(limit.office));
    setLimitAmount(limit.amount);
  }

  async function toggleLimit(limit: DailyLimit) {
    try {
      await updateDailyLimit(limit.id, {
        is_active: !limit.is_active,
      });
      await loadData();
    } catch (error) {
      setError(getApiErrorMessage(error, 'Не удалось изменить статус дневного лимита.'));
    }
  }

  async function removeLimit(id: number) {

    try {
      await deleteDailyLimit(id);
      await loadData();
    } catch (error) {
      setError(getApiErrorMessage(error, 'Не удалось отключить дневной лимит.'));
    }
  }

  async function handleWeeklySubmit(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setError('');

    const data: Omit<WeeklySchedule, 'id'> = {
      office: Number(weeklyForm.office),
      weekday: Number(weeklyForm.weekday),
      is_working_day: true,
      order_open_time: weeklyForm.order_open_time,
      order_close_time: weeklyForm.order_close_time,
      planned_delivery_time: weeklyForm.planned_delivery_time,
    };

    try {
      const existing = weeklySchedules.find(
        (item) => item.office === data.office && item.weekday === data.weekday,
      );
      const scheduleId = editingWeekly ?? existing?.id;

      if (scheduleId) {
        await updateWeeklySchedule(scheduleId, data);
      } else {
        await createWeeklySchedule(data);
      }

      setWeeklyForm(emptyWeeklyForm);
      setEditingWeekly(null);
      await loadData();
    } catch (error) {
      setError(getApiErrorMessage(error, 'Не удалось сохранить расписание.'));
    } finally {
      setSaving(false);
    }
  }

  function editWeekly(item: WeeklySchedule) {
    setEditingWeekly(item.id);
    setWeeklyForm({
      office: String(item.office),
      weekday: String(item.weekday),
      order_open_time: item.order_open_time || '08:00',
      order_close_time: item.order_close_time || '10:00',
      planned_delivery_time: item.planned_delivery_time || '12:00',
    });
  }

  async function removeWeekly(id: number) {

    try {
      await deleteWeeklySchedule(id);
      await loadData();
    } catch (error) {
      setError(getApiErrorMessage(error, 'Не удалось удалить запись расписания.'));
    }
  }

  async function handleExceptionSubmit(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setError('');

    const data: Omit<ScheduleException, 'id'> = {
      office: Number(exceptionForm.office),
      date: exceptionForm.date,
      exception_type: exceptionForm.exception_type,
      is_working_day: Boolean(exceptionForm.order_open_time || exceptionForm.order_close_time || exceptionForm.planned_delivery_time),
      order_open_time: exceptionForm.order_open_time || null,
      order_close_time: exceptionForm.order_close_time || null,
      planned_delivery_time: exceptionForm.planned_delivery_time || null,
      comment: exceptionForm.comment,
    };

    try {
      if (editingException) {
        await updateScheduleException(editingException, data);
      } else {
        await createScheduleException(data);
      }

      setExceptionForm(emptyExceptionForm);
      setEditingException(null);
      await loadData();
    } catch (error) {
      setError(getApiErrorMessage(error, 'Не удалось сохранить исключение.'));
    } finally {
      setSaving(false);
    }
  }

  function editException(item: ScheduleException) {
    setEditingException(item.id);
    setExceptionForm({
      office: String(item.office),
      date: item.date,
      exception_type: item.exception_type,
      order_open_time: item.is_working_day ? item.order_open_time?.slice(0, 5) ?? '' : '',
      order_close_time: item.is_working_day ? item.order_close_time?.slice(0, 5) ?? '' : '',
      planned_delivery_time: item.is_working_day ? item.planned_delivery_time?.slice(0, 5) ?? '' : '',
      comment: item.comment || '',
    });
  }

  async function removeException(id: number) {

    try {
      await deleteScheduleException(id);
      await loadData();
    } catch (error) {
      setError(getApiErrorMessage(error, 'Не удалось удалить исключение.'));
    }
  }

  const filteredWeekly = weeklySchedules.filter(
    (item) => !officeFilter || item.office === Number(officeFilter),
  );

  const filteredExceptions = exceptions.filter(
    (item) => !officeFilter || item.office === Number(officeFilter),
  );

  if (loading) {
    return <div className="settings-page">Загрузка настроек...</div>;
  }

  return (
    <div className="settings-page">
      <div className="settings-header">
        <div>
          <h1>{admin ? 'Лимиты' : 'Окна заказа'}</h1>
          <p>{admin ? 'Лимиты питания и расписание офисов' : 'Расписание приёма заказов и доставки по офисам'}</p>
        </div>
        <button className="settings-refresh" onClick={() => void loadData()}>
          Обновить
        </button>
      </div>

      {confirmation && <InlineConfirmation message={confirmation.message} action="Подтвердить" cancel={() => setConfirmation(undefined)} confirm={() => { confirmation.run(); setConfirmation(undefined); }} />}
      {error && (
        <div className="settings-error" role="alert">
          {error}
          <button onClick={() => setError('')}>×</button>
        </div>
      )}

      <div className="settings-tabs">
        {admin && <button
          className={activeTab === 'limits' ? 'active' : ''}
          onClick={() => setActiveTab('limits')}
        >
          Дневные лимиты
        </button>}
        <button
          className={activeTab === 'weekly' ? 'active' : ''}
          onClick={() => setActiveTab('weekly')}
        >
          Недельное расписание
        </button>
        <button
          className={activeTab === 'exceptions' ? 'active' : ''}
          onClick={() => setActiveTab('exceptions')}
        >
          Исключения и праздники
        </button>
      </div>

      {activeTab === 'limits' && (
        <section className="settings-section">
          <h2>Дневные лимиты офисов</h2>
          <p className="settings-description">
            Общий бюджет на заказы всех сотрудников офиса за день. Новый лимит применяется сразу. Оформленные заказы сохраняются и учитываются в остатке.
          </p>

          <form className="settings-form" onSubmit={handleLimitSubmit}>
            <label>
              Офис
              <select
                required
                value={limitOffice}
                onChange={(event) => setLimitOffice(event.target.value)}
              >
                <option value="">Выберите офис</option>
                {offices.map((office) => (
                  <option key={office.id} value={office.id}>
                    {[office.organization_name, office.name].filter(Boolean).join(' — ')}
                  </option>
                ))}
              </select>
            </label>

            <label>
              Лимит в рублях
              <input
                type="number"
                min="0"
                step="0.01"
                required
                value={limitAmount}
                onChange={(event) => setLimitAmount(event.target.value)}
                placeholder="Например, 500"
              />
            </label>

            <div className="settings-form-actions">
              <button type="submit" disabled={saving}>
                {saving
                  ? 'Сохранение...'
                  : editingLimit
                    ? 'Сохранить изменения'
                    : 'Добавить лимит'}
              </button>
              {editingLimit && (
                <button
                  type="button"
                  className="secondary"
                  onClick={() => {
                    setEditingLimit(null);
                    setLimitOffice('');
                    setLimitAmount('');
                  }}
                >
                  Отмена
                </button>
              )}
            </div>
          </form>

          <div className="settings-list">
            {limits.length === 0 && (
              <p className="settings-empty">Дневные лимиты ещё не добавлены.</p>
            )}

            {limits.filter((limit) => !officeFilter || String(limit.office) === officeFilter).map((limit) => (
              <div className="settings-list-item" key={limit.id}>
                <div>
                  <strong>{limit.office_name}</strong>
                  <span>{Number(limit.amount).toLocaleString('ru-RU')} ₽ в день</span>
                  <small>{limit.is_active ? 'Активен' : 'Отключён'}</small>
                </div>
                <div className="settings-item-actions">
                  <button onClick={() => editLimit(limit)}>Изменить</button>
                  <button onClick={() => void toggleLimit(limit)}>
                    {limit.is_active ? 'Отключить' : 'Включить'}
                  </button>
                  <button
                    className="danger"
                    onClick={() => setConfirmation({ message: 'Отключить этот дневной лимит?', run: () => void removeLimit(limit.id) })}
                  >
                    Удалить
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {activeTab === 'weekly' && (
        <section className="settings-section">
          <h2>Недельное расписание офисов</h2>
          <p className="settings-description">
            {admin ? 'Новое расписание применяется сразу, включая сегодняшний день, если на него нет исключения. Оформленные заказы сохраняются.' : 'Время приёма заказов по офисам вашей кухни.'}
          </p>

          {admin && (
            <form className="settings-form" onSubmit={handleWeeklySubmit}>
              <label>
                Офис
                <select
                  required
                  value={weeklyForm.office}
                  onChange={(event) =>
                    setWeeklyForm({ ...weeklyForm, office: event.target.value })
                  }
                >
                  <option value="">Выберите офис</option>
                  {offices.map((office) => (
                    <option key={office.id} value={office.id}>
                      {getOfficeName(office.id)}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                День недели
                <select
                  value={weeklyForm.weekday}
                  onChange={(event) =>
                    setWeeklyForm({ ...weeklyForm, weekday: event.target.value })
                  }
                >
                  {weekdays.map((day, index) => (
                    <option key={index} value={index}>{day}</option>
                  ))}
                </select>
              </label>

                <div className="settings-time-grid">
                  <label>
                    Открытие заказов
                    <input
                      type="time"
                      required
                      value={weeklyForm.order_open_time}
                      onChange={(event) =>
                        setWeeklyForm({
                          ...weeklyForm,
                          order_open_time: event.target.value,
                        })
                      }
                    />
                  </label>
                  <label>
                    Закрытие заказов
                    <input
                      type="time"
                      required
                      value={weeklyForm.order_close_time}
                      onChange={(event) =>
                        setWeeklyForm({
                          ...weeklyForm,
                          order_close_time: event.target.value,
                        })
                      }
                    />
                  </label>
                  <label>
                    Плановая доставка
                    <input
                      type="time"
                      required
                      value={weeklyForm.planned_delivery_time}
                      onChange={(event) =>
                        setWeeklyForm({
                          ...weeklyForm,
                          planned_delivery_time: event.target.value,
                        })
                      }
                    />
                  </label>
                </div>


              <div className="settings-form-actions">
                <button type="submit" disabled={saving}>
                  {saving ? 'Сохранение...' : editingWeekly ? 'Сохранить' : 'Добавить расписание'}
                </button>
                {editingWeekly && (
                  <button
                    type="button"
                    className="secondary"
                    onClick={() => {
                      setEditingWeekly(null);
                      setWeeklyForm(emptyWeeklyForm);
                    }}
                  >
                    Отмена
                  </button>
                )}
              </div>
            </form>
          )}

          <label className="settings-filter">
            Фильтр по офису
            <select
              value={officeFilter}
              onChange={(event) => setOfficeFilter(event.target.value)}
            >
              <option value="">Все офисы</option>
              {offices.map((office) => (
                <option key={office.id} value={office.id}>
                  {getOfficeName(office.id)}
                </option>
              ))}
            </select>
          </label>

          <div className="settings-list">
            {filteredWeekly.length === 0 && (
              <p className="settings-empty">Расписание ещё не настроено.</p>
            )}

            {filteredWeekly.map((item) => (
              <div className="settings-list-item" key={item.id}>
                <div>
                  <strong>{getOfficeName(item.office)}</strong>
                  <span>{weekdays[item.weekday]}</span>
                  <small>
                    {item.is_working_day
                      ? `Заказы: ${item.order_open_time}–${item.order_close_time}; доставка: ${item.planned_delivery_time}`
                      : 'Нерабочий день'}
                  </small>
                </div>
                {admin && (
                  <div className="settings-item-actions">
                    <button onClick={() => editWeekly(item)}>Изменить</button>
                    <button
                      className="danger"
                      onClick={() => setConfirmation({ message: 'Удалить запись расписания?', run: () => void removeWeekly(item.id) })}
                    >
                      Удалить
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        </section>
      )}

      {activeTab === 'exceptions' && (
        <section className="settings-section">
          <h2>Исключения и праздничные дни</h2>
          <p className="settings-description">
            {admin ? 'Добавьте выходные, праздники или особое расписание на выбранную дату.' : 'Особые дни и часы приёма заказов в офисах вашей кухни.'}
          </p>

          {admin && (
            <form className="settings-form" onSubmit={handleExceptionSubmit}>
              <label>
                Офис
                <select
                  required
                  value={exceptionForm.office}
                  onChange={(event) =>
                    setExceptionForm({ ...exceptionForm, office: event.target.value })
                  }
                >
                  <option value="">Выберите офис</option>
                  {offices.map((office) => (
                    <option key={office.id} value={office.id}>
                      {getOfficeName(office.id)}
                    </option>
                  ))}
                </select>
              </label>

              <DateField label="Дата" value={exceptionForm.date} required
                onChange={(date) => setExceptionForm({ ...exceptionForm, date })} />

              <label>
                Тип исключения
                <select
                  value={exceptionForm.exception_type}
                  onChange={(event) =>
                    setExceptionForm({
                      ...exceptionForm,
                      exception_type: event.target.value as ScheduleException['exception_type'],
                    })
                  }
                >
                  <option value="holiday">Праздник</option>
                  <option value="day_off">Выходной</option>
                  <option value="special">Особое расписание</option>
                </select>
              </label>

              <p className="settings-description">
                Для рабочего дня укажите время приёма заказов и доставки. Оставьте все поля времени пустыми для нерабочего дня.
              </p>

              <div className="settings-time-grid">
                <label>
                  Открытие заказов
                  <input
                    type="time"
                    value={exceptionForm.order_open_time}
                    onChange={(event) =>
                      setExceptionForm({
                        ...exceptionForm,
                        order_open_time: event.target.value,
                      })
                    }
                  />
                </label>
                <label>
                  Закрытие заказов
                  <input
                    type="time"
                    value={exceptionForm.order_close_time}
                    onChange={(event) =>
                      setExceptionForm({
                        ...exceptionForm,
                        order_close_time: event.target.value,
                      })
                    }
                  />
                </label>
                <label>
                  Плановая доставка
                  <input
                    type="time"
                    value={exceptionForm.planned_delivery_time}
                    onChange={(event) =>
                      setExceptionForm({
                        ...exceptionForm,
                        planned_delivery_time: event.target.value,
                      })
                    }
                  />
                </label>
              </div>

              <label>
                Комментарий
                <input
                  type="text"
                  value={exceptionForm.comment}
                  onChange={(event) =>
                    setExceptionForm({ ...exceptionForm, comment: event.target.value })
                  }
                  placeholder="Например, праздничный день"
                />
              </label>

              <div className="settings-form-actions">
                <button type="submit" disabled={saving}>
                  {saving ? 'Сохранение...' : editingException ? 'Сохранить' : 'Добавить исключение'}
                </button>
                {editingException && (
                  <button
                    type="button"
                    className="secondary"
                    onClick={() => {
                      setEditingException(null);
                      setExceptionForm(emptyExceptionForm);
                    }}
                  >
                    Отмена
                  </button>
                )}
              </div>
            </form>
          )}

          <label className="settings-filter">
            Фильтр по офису
            <select
              value={officeFilter}
              onChange={(event) => setOfficeFilter(event.target.value)}
            >
              <option value="">Все офисы</option>
              {offices.map((office) => (
                <option key={office.id} value={office.id}>
                  {getOfficeName(office.id)}
                </option>
              ))}
            </select>
          </label>

          <div className="settings-list">
            {filteredExceptions.length === 0 && (
              <p className="settings-empty">Исключений пока нет.</p>
            )}

            {filteredExceptions.map((item) => (
              <div className="settings-list-item" key={item.id}>
                <div>
                  <strong>{getOfficeName(item.office)}</strong>
                  <span>
                    {item.date} · {
                      item.exception_type === 'holiday'
                        ? 'Праздник'
                        : item.exception_type === 'day_off'
                          ? 'Выходной'
                          : 'Особое расписание'
                    }
                  </span>
                  <small>
                    {item.is_working_day
                      ? `Заказы: ${item.order_open_time || '—'}–${item.order_close_time || '—'}; доставка: ${item.planned_delivery_time || '—'}`
                      : 'Нерабочий день'}
                    {item.comment ? ` · ${item.comment}` : ''}
                  </small>
                </div>
                {admin && (
                  <div className="settings-item-actions">
                    <button onClick={() => editException(item)}>Изменить</button>
                    <button
                      className="danger"
                      onClick={() => setConfirmation({ message: 'Удалить исключение из расписания?', run: () => void removeException(item.id) })}
                    >
                      Удалить
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}