import InlineConfirmation from '../components/InlineConfirmation';
import { useEffect, useState } from 'react';
import { Link, useLocation, useSearchParams } from 'react-router-dom';
import { CalendarDays, Plus, Utensils } from 'lucide-react';
import { api, getApiErrorMessage } from '../api';
import WeeklyCalendar, { dateLabel, fullDate, isoDate } from '../components/WeeklyCalendar';
import './SettingsPage.css';
import './MenuPlanningPage.css';

type Product = { id: number; name: string; category: string; price: string | number; photo: string | null };
type Portion = { product: number; name: string; quantity: number; reserved: number; available: number; price: string | number; photo: string | null };
type Plan = { date: string; published: boolean; items: Portion[] };
type PlanningData = {
  office: string;
  timezone: string;
  products: Product[];
  plans: Plan[];
  schedule: { is_working_day: boolean; planned_delivery_time: string | null } | null;
};

const money = new Intl.NumberFormat('ru-RU', { style: 'currency', currency: 'RUB', maximumFractionDigits: 2 });

function DishPhoto({ src }: { src: string | null }) {
  const [failedSource, setFailedSource] = useState<string | null>(null);
  return src && src !== failedSource
    ? <img src={src} alt="" onError={() => setFailedSource(src)} />
    : <div className="planning-product-placeholder"><Utensils size={22} aria-hidden="true" /></div>;
}

export default function MenuPlanningPage() {
  const summary = useLocation().pathname.endsWith('/portions');
  const [params, setParams] = useSearchParams();
  const requested = params.get('date') ?? '';
  const date = /^\d{4}-\d{2}-\d{2}$/.test(requested) && !Number.isNaN(Date.parse(requested))
    ? requested : isoDate(new Date());
  const [data, setData] = useState<PlanningData>();
  const [drafts, setDrafts] = useState<Record<string, Record<number, number>>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [deleteDate, setDeleteDate] = useState('');
  const [bulkQuantity, setBulkQuantity] = useState('');
  const [editingDate, setEditingDate] = useState('');
  const editingPublished = editingDate === date;


  const plan = data?.plans.find((item) => item.date === date);
  const products = data?.products ?? [];
  const items = drafts[date] ?? Object.fromEntries((plan?.items ?? []).map((item) => [item.product, item.quantity]));
  const selectedIds = Object.keys(items).map(Number);
  const categories = [...new Set(products.map((product) => product.category))];
  const officeToday = new Intl.DateTimeFormat('sv-SE', { timeZone: data?.timezone }).format(new Date());
  const canDelete = date >= officeToday;
  const ready = data && !loading;
  const valid = selectedIds.length > 0 && selectedIds.every((id) =>
    Number.isInteger(items[id]) && items[id] >= (plan?.published ? (plan.items.find((item) => item.product === id)?.reserved ?? 0) : 1));

  function setDate(next: string) {
    if (next) setParams({ date: next });
  }

  function setItems(next: Record<number, number>) {
    setDrafts((current) => ({ ...current, [date]: next }));
  }

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');
    setNotice('');
    api.get<PlanningData>('/menus/planning/', { params: { date } })
      .then(({ data: result }) => { if (active) setData(result); })
      .catch((failure) => {
        if (active) {
          setData(undefined);
          setError(getApiErrorMessage(failure, 'Не удалось загрузить календарь.'));
        }
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [date]);

  async function refreshPlan() {
    const { data: result } = await api.get<PlanningData>('/menus/planning/', { params: { date } });
    setData(result);
    setEditingDate('');
    setDrafts((current) => {
      const next = { ...current };
      delete next[date];
      return next;
    });
  }

  async function save(publish = false) {
    setSaving(true);
    setError('');
    setNotice('');
    const replacing = !summary && editingPublished;
    try {
      await api.put('/menus/planning/', {
        date, publish, replace_menu: replacing,
        items: selectedIds.map((product) => ({ product, quantity: items[product] })),
      });
      await refreshPlan();
      setNotice(replacing ? 'Опубликованное меню обновлено.' : publish
        ? 'Меню опубликовано.' : summary ? 'Количество порций сохранено.' : 'Черновик сохранён.');
    } catch (failure) {
      setError(getApiErrorMessage(failure, 'Не удалось сохранить меню.'));
    } finally {
      setSaving(false);
    }
  }

  async function removeMenu() {
    setDeleteDate('');
    setSaving(true);
    setError('');
    setNotice('');
    try {
      await api.delete('/menus/planning/', { data: { date } });
      await refreshPlan();
      setNotice('Меню удалено из календаря. Оформленные заказы сохранены.');
    } catch (failure) {
      setError(getApiErrorMessage(failure, 'Не удалось удалить меню.'));
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="planning-page">
      <header className="planning-heading">
        <CalendarDays size={28} aria-hidden="true" />
        <div><h1>{summary ? 'Сводка по порциям' : 'Календарь меню'}</h1>{data && <p>{data.office} · {data.timezone}</p>}</div>
      </header>


      <WeeklyCalendar date={date} onChange={setDate} disabled={saving} label="Перейти к дате" caption={(day) => {
        const entry = data?.plans.find((item) => item.date === day);
        return entry?.published
          ? { text: 'Опубликовано', shortText: 'Есть меню', tone: 'available' }
          : entry ? { text: 'Черновик', tone: 'draft' } : 'Нет меню';
      }} />

      {canDelete && deleteDate === date && <InlineConfirmation message="Удалить меню на эту дату? Оформленные заказы сохранятся."
        action="Удалить меню" cancel={() => setDeleteDate('')} confirm={() => void removeMenu()} busy={saving} />}
      {error && <p className="settings-error" role="alert">{error}</p>}
      {notice && <p className="planning-notice" role="status">{notice}</p>}
      {loading && <p role="status">Загружаем меню…</p>}

      {ready && (
        <div className="planning-day-heading">
          <div>
            <h2>{dateLabel(date, fullDate)}</h2>
            <p>{data.schedule?.is_working_day
              ? data.schedule.planned_delivery_time ? `Доставка к ${data.schedule.planned_delivery_time.slice(0, 5)} по времени офиса` : 'Время доставки не задано'
              : 'На эту дату нет рабочего расписания'}</p>
          </div>
          <span>{plan?.published ? 'Опубликовано' : plan ? 'Черновик' : 'Меню не составлено'}</span>
        </div>
      )}

      {ready && summary && (
        <section className="planning-calendar">
          <h3>Количество порций</h3>
          {!plan?.published && <p>Укажите новые порции. Ранее заказанные порции сохранятся отдельно.</p>}
          {!selectedIds.length ? <p>Добавьте блюда во вкладке «Календарь меню».</p> : (
            <>
              <div className="planning-bulk">
                <label>Порций для каждого блюда <input type="number" min={1} value={bulkQuantity}
                  onChange={(event) => setBulkQuantity(event.target.value)} /></label>
                <button type="button" className="planning-secondary" disabled={saving || !Number.isInteger(Number(bulkQuantity)) || Number(bulkQuantity) < 1}
                  onClick={() => {
                    const quantity = Number(bulkQuantity);
                    const blocked = plan?.published && plan.items.find((item) => item.reserved > quantity);
                    if (blocked) {
                      setError(`Для блюда «${blocked.name}» уже заказано ${blocked.reserved} порц. Увеличьте количество.`);
                      return;
                    }
                    setError('');
                    setItems(Object.fromEntries(selectedIds.map((id) => [id, quantity])));
                  }}>Применить ко всем</button>
              </div>
              <div className="planning-table-scroll">
                <table className="planning-table">
                  <thead><tr><th>Блюдо</th><th>{plan?.published ? 'Порций всего' : 'Новые порции'}</th><th>Заказано</th><th>Останется доступно</th></tr></thead>
                  <tbody>{selectedIds.map((id) => {
                    const item = plan?.items.find((entry) => entry.product === id);
                    const name = products.find((entry) => entry.id === id)?.name ?? item?.name;
                    const reserved = item?.reserved ?? 0;
                    return <tr key={id}><th scope="row"><span className="planning-dish-cell"><DishPhoto src={products.find((entry) => entry.id === id)?.photo ?? item?.photo ?? null} />{name}</span></th>
                      <td><input aria-label={`Порции: ${name}`} type="number" min={plan?.published ? reserved : 1}
                        value={Number.isNaN(items[id]) ? '' : items[id]} disabled={saving}
                        onChange={(event) => setItems({ ...items, [id]: event.target.valueAsNumber })} /></td>
                      <td>{reserved}</td><td>{Math.max(0, (items[id] || 0) - (plan?.published ? reserved : 0))}</td></tr>;
                  })}</tbody>
                </table>
              </div>
              <button className="primary-button planning-action" type="button" disabled={!valid || saving} onClick={() => void save()}>Сохранить порции</button>
            </>
          )}
        </section>
      )}

      {ready && !summary && (plan?.published && !editingPublished ? (
        <section className="planning-calendar">
          <h3>Опубликованное меню</h3>
          <ul className="planning-published">{plan.items.map((item) => <li key={item.product}>
            <span className="planning-dish-cell"><DishPhoto src={item.photo} />{item.name}</span>
            <strong>{money.format(Number(item.price))}</strong>
          </li>)}</ul>
          <div className="planning-footer">
            <Link className="privacy-link" to={`/manager/portions?date=${date}`}>Изменить количество порций</Link>
            <button className="planning-secondary" type="button" disabled={saving} onClick={() => setEditingDate(date)}>Изменить меню</button>
            {canDelete && <button className="planning-secondary planning-danger" type="button" disabled={saving} onClick={() => setDeleteDate(date)}>Удалить меню</button>}
          </div>
        </section>
      ) : (
        <>
          <div className="planning-menu-toolbar">
            <h3>Блюда офиса <span>Выбрано {selectedIds.length}</span></h3>
            <label>Копировать меню
              <select key={date} value="" disabled={saving} onChange={(event) => {
                const source = data.plans.find((entry) => entry.date === event.target.value);
                if (source) setItems(Object.fromEntries(source.items.filter((item) =>
                  products.some((product) => product.id === item.product),
                ).map((item) => [item.product, Math.max(1, item.quantity)])));
              }}>
                <option value="">Выберите исходную дату</option>
                {data.plans.filter((entry) => entry.date !== date).map((entry) =>
                  <option key={entry.date} value={entry.date}>{dateLabel(entry.date, fullDate)}</option>)}
              </select>
            </label>
          </div>
          {plan?.items.filter((item) => item.product in items && !products.some((product) => product.id === item.product))
            .map((item) => (
              <div className="planning-unavailable-dish" key={item.product}>
                <span className="planning-dish-cell"><DishPhoto src={item.photo} />{item.name} · снято из каталога</span>
                <button className="planning-secondary" type="button" disabled={saving} onClick={() => {
                  const next = { ...items };
                  delete next[item.product];
                  setItems(next);
                }}>Убрать</button>
              </div>
            ))}
          {!products.length && <p>Администратор ещё не назначил цены блюдам этого офиса.</p>}
          {products.some(({ id }) => !(id in items)) && <button type="button" className="planning-secondary" disabled={saving}
            onClick={() => setItems({ ...Object.fromEntries(products.map(({ id }) => [id, 1])), ...items })}>
            Добавить все блюда
          </button>}
          {categories.map((category) => <section key={category} className="planning-category">
            <h4>{category}</h4>
            <div className="planning-products">
              {products.filter((product) => product.category === category).map((product) => {
                const selected = product.id in items;
                return <article key={product.id} className={selected ? 'selected' : undefined}>
                  <DishPhoto src={product.photo} />
                  <div><strong>{product.name}</strong><span>{money.format(Number(product.price))}</span></div>
                  <button type="button" disabled={saving} aria-pressed={selected} aria-label={`${selected ? 'Убрать' : 'Добавить'}: ${product.name}`} onClick={() => {
                    const next = { ...items };
                    if (selected) delete next[product.id];
                    else next[product.id] = 1;
                    setItems(next);
                  }}>{selected ? 'Убрать' : <><Plus size={15} aria-hidden="true" /> Добавить</>}</button>
                </article>;
              })}
            </div>
          </section>)}
          <div className="planning-footer">
            {canDelete && plan && !editingPublished && <button className="planning-secondary planning-danger" type="button" disabled={saving} onClick={() => setDeleteDate(date)}>Удалить черновик</button>}
            {editingPublished ? (
              <button className="planning-secondary" type="button" disabled={saving} onClick={() => {
                setItems(Object.fromEntries((plan?.items ?? []).map((item) => [item.product, item.quantity])));
                setEditingDate('');
              }}>Отмена</button>
            ) : <button className="planning-secondary" type="button" disabled={!valid || saving} onClick={() => void save()}>Сохранить черновик</button>}
            <button className="primary-button planning-action" type="button" disabled={!valid || saving} onClick={() => void save(true)}>
              {editingPublished ? 'Сохранить изменения' : 'Опубликовать меню'}
            </button>
          </div>
        </>
      ))}
    </section>
  );
}
