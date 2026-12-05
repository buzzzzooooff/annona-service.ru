import { useEffect, useState, type FormEvent } from 'react';
import { api, getApiErrorMessage } from '../api';

type Message = { id: number; author_name: string; text: string; created_at: string };

export default function OrderConversation({ order, writable, refresh }: { order: number; writable: boolean; refresh: number }) {
  const [rows, setRows] = useState<Message[]>([]);
  const [text, setText] = useState('');
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);
  const path = `/orders/${order}/messages/`;
  useEffect(() => {
    let current = true;
    api.get<Message[]>(path).then(({ data }) => { if (current) setRows(data); })
      .catch((failure) => { if (current) setError(getApiErrorMessage(failure, 'Не удалось загрузить сообщения.')); });
    return () => { current = false; };
  }, [path, refresh]);

  async function send(event: FormEvent) {
    event.preventDefault();
    if (!text.trim() || saving) return;
    setSaving(true);
    setError('');
    try {
      const { data } = await api.post<Message>(path, { text: text.trim() });
      setRows((current) => current.some((message) => message.id === data.id) ? current : [...current, data]);
      setText('');
    } catch (failure) { setError(getApiErrorMessage(failure, 'Не удалось отправить сообщение.')); }
    finally { setSaving(false); }
  }

  return <section className="orders-filter-panel">
    <h3>Переписка по заказу</h3>
    {error && <p role="alert">{error}</p>}
    {!rows.length && <p>Сообщений пока нет.</p>}
    {rows.map((message) => <article key={message.id}>
      <strong>{message.author_name}</strong> · <small>{new Date(message.created_at).toLocaleString('ru-RU')}</small>
      <p style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{message.text}</p>
    </article>)}
    {writable && <form onSubmit={send} className="orders-filters">
      <label>Сообщение<textarea value={text} onChange={(event) => setText(event.target.value)} maxLength={500} required /></label>
      <button className="orders-reset-button" type="submit" disabled={!text.trim() || saving}>Отправить</button>
    </form>}
  </section>;
}
