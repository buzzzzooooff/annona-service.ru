import { useOfficeScope } from '../officeScope';
import { useEffect, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { api, getApiErrorMessage } from '../api';
import './SettingsPage.css';

type Event = { id: number; occurred_at: string; actor: string; role: string; action: string; method: string; path: string; details: Record<string, unknown> };
type Message = { id: number; order: number; author_name: string; employee_name: string; text: string; created_at: string };
type Filters = { actor: string; role: string; action: string; date_from: string; date_to: string; q: string };
type Choices = { actors: string[]; actions: string[]; roles: { value: string; label: string }[] };
const emptyFilters: Filters = { actor: '', role: '', action: '', date_from: '', date_to: '', q: '' };
const emptyChoices: Choices = { actors: [], actions: [], roles: [] };
const formatTime = (date: string) => new Date(date).toLocaleString('ru-RU', {
  dateStyle: 'medium', timeStyle: 'short', timeZone: 'Europe/Moscow',
});
const labels: Record<string, string> = {
  id: 'Запись', order_id: 'Заказ', orders: 'Заказы', order_ids: 'Заказы', date: 'Дата меню',
  office_id: 'Офис', office: 'Офис', product: 'Блюдо', delivery_date: 'Дата доставки',
  planned_arrival: 'Плановое прибытие (МСК)', username: 'Логин', status: 'Статус', previous_status: 'Прежний статус',
};
const statusLabels: Record<string, string> = {
  new: 'Новый', accepted: 'Принят', preparing: 'В подготовке', packing: 'Комплектуется',
  ready: 'Готов к отправке', on_the_way: 'В пути', arrived: 'Прибыл', cancelled: 'Отменён',
  planned: 'Запланирована', delayed: 'Задерживается', in_progress: 'В работе',
  waiting: 'Ожидает ответа', resolved: 'Решено', closed: 'Закрыто',
};

export default function AdminControlPage() {
  const { officeId } = useOfficeScope();
  const [tab, setTab] = useState<'audit' | 'messages'>('audit');
  const [draft, setDraft] = useState(emptyFilters);
  const [filters, setFilters] = useState(emptyFilters);
  const [choices, setChoices] = useState(emptyChoices);
  function setField(key: keyof Filters, value: string) {
    setDraft((current) => ({ ...current, [key]: value }));
  }
  function reset() {
    setDraft(emptyFilters);
    setFilters(emptyFilters);
    setPage(1);
  }
  const [page, setPage] = useState(1);
  const [rows, setRows] = useState<(Event | Message)[]>([]);
  const [next, setNext] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    let current = true;
    setLoading(true);
    setError('');
    const path = tab === 'audit' ? '/auth/audit/' : '/orders/messages/';
    const params = tab === 'audit' ? { ...filters, page } : { q: filters.q, page, office_id: officeId };
    api.get<{ items: (Event | Message)[]; has_more: boolean; filters?: Choices }>(path, { params })
      .then(({ data }) => {
        if (!current) return;
        setRows(data.items);
        setNext(data.has_more);
        if (data.filters) setChoices(data.filters);
      })
      .catch((failure) => { if (current) setError(getApiErrorMessage(failure, 'Не удалось загрузить данные.')); })
      .finally(() => { if (current) setLoading(false); });
    return () => { current = false; };
  }, [tab, filters, page, officeId]);

  function submit(event: FormEvent) {
    event.preventDefault();
    setFilters({ ...draft, q: draft.q.trim() });
    setPage(1);
  }

  const pagination = (page > 1 || next) && <div className="settings-item-actions control-pagination">
          <button disabled={page === 1} onClick={() => setPage(page - 1)}>Назад</button>
          <span>Страница {page}</span>
          <button disabled={!next} onClick={() => setPage(page + 1)}>Дальше</button>
        </div>;

  return <section className="settings-page admin-control-page">
    <header className="settings-header"><div><h1>Контроль</h1></div></header>
    <nav className="settings-tabs" aria-label="Разделы контроля">
      <button className={tab === 'audit' ? 'active' : ''} onClick={() => { setTab('audit'); reset(); }}>Журнал событий</button>
      <button className={tab === 'messages' ? 'active' : ''} onClick={() => { setTab('messages'); reset(); }}>Переписки по заказам</button>
    </nav>
    <section className="settings-section">
      <form className="settings-form control-filters" onSubmit={submit}>
        {tab === 'audit' && <>
          <label>Пользователь<select value={draft.actor} onChange={(event) => setField('actor', event.target.value)}>
            <option value="">Все пользователи</option>
            {choices.actors.map((name) => <option key={name}>{name}</option>)}
          </select></label>
          <label>Роль<select value={draft.role} onChange={(event) => setField('role', event.target.value)}>
            <option value="">Все роли</option>
            {choices.roles.map(({ value, label }) => <option key={value} value={value}>{label}</option>)}
          </select></label>
          <label>Действие<select value={draft.action} onChange={(event) => setField('action', event.target.value)}>
            <option value="">Все действия</option>
            {choices.actions.map((action) => <option key={action}>{action}</option>)}
          </select></label>
          <fieldset className="control-period">
            <legend>Период</legend>
            <label><input aria-label="Начало периода" type="date" value={draft.date_from} max={draft.date_to || undefined}
              onChange={(event) => setField('date_from', event.target.value)} /></label>
            <label><input aria-label="Конец периода" type="date" value={draft.date_to} min={draft.date_from || undefined}
              onChange={(event) => setField('date_to', event.target.value)} /></label>
          </fieldset>
        </>}
        <label>{tab === 'audit' ? 'Поиск по деталям' : 'Номер заказа, имя или текст'}
          <input type="search" value={draft.q} onChange={(event) => setField('q', event.target.value)} />
        </label>
        <div className="settings-form-actions control-actions">
          <button type="submit">{tab === 'audit' ? 'Применить фильтры' : 'Найти'}</button>
          <button className="orders-reset-button" type="button" onClick={reset}>Сбросить</button>
        </div>
      </form>
      {error && <p className="settings-error" role="alert">{error}</p>}
      {loading ? <p role="status">Загрузка…</p> : !error && <>
        {!rows.length && <p>По выбранным условиям записи не найдены.</p>}
        {pagination}
        <div className="settings-list">
          {rows.map((entry) => 'actor' in entry ? <article className="settings-list-item" key={entry.id}>
            <div className="control-event">
              <strong>{entry.action}</strong>
              <span>{entry.actor}{entry.role && ` · ${choices.roles.find((role) => role.value === entry.role)?.label ?? entry.role}`}
                {' · '}<time dateTime={entry.occurred_at}>{formatTime(entry.occurred_at)}</time></span>
              <dl>{Object.entries(entry.details).filter(([key, value]) => labels[key] && value !== '').map(([key, value]) =>
                <div key={key}><dt>{labels[key]}</dt><dd>{key === 'planned_arrival' && typeof value === 'string'
                  ? formatTime(value)
                  : key === 'status' || key === 'previous_status' ? statusLabels[String(value)] ?? String(value)
                    : Array.isArray(value) ? value.join(', ') : String(value)}</dd></div>)}</dl>
            </div>
          </article> : <article className="settings-list-item" key={entry.id}>
            <div><Link className="privacy-link" to={`/orders?order=${entry.order}`}>Заказ №{entry.order} · {entry.employee_name}</Link>
              <span>{entry.author_name} · {formatTime(entry.created_at)}</span><p style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{entry.text}</p></div>
          </article>)}
        </div>
        {pagination}
      </>}
    </section>
  </section>;
}
