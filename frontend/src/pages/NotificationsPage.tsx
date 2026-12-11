import { useEffect, useState } from 'react';
import { api } from '../api';

type NotificationItem = {
  id: number;
  notification_type: string;
  title: string;
  message: string;
  delivery: number | null;
  delivery_reference: string | null;
  created_at: string;
  read_at: string | null;
  is_read: boolean;
};

const cardStyle = {
  background: '#fff',
  border: '1px solid var(--border-cool)',
  borderRadius: 'var(--workspace-panel-radius, 14px)',
  boxShadow: 'var(--workspace-panel-shadow, none)',
  padding: 20,
  marginBottom: 12,
} as const;

const buttonStyle = {
  border: 0,
  borderRadius: 9,
  padding: '10px 14px',
  background: 'var(--accent)',
  color: '#fff',
  fontWeight: 600,
  cursor: 'pointer',
} as const;

export default function NotificationsPage() {
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [workingId, setWorkingId] = useState<number | null>(null);
  const [markingAll, setMarkingAll] = useState(false);

  async function loadNotifications() {
    try {
      setError('');
      const response = await api.get<NotificationItem[]>('/notifications/');
      setNotifications(response.data);
      window.dispatchEvent(new CustomEvent('annona-unread', { detail: response.data.filter((item) => !item.is_read).length }));
    } catch {
      setError('Не удалось загрузить уведомления. Попробуйте обновить страницу.');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadNotifications();
    const timer = window.setInterval(() => { if (!document.hidden) void loadNotifications(); }, 20_000);
    return () => window.clearInterval(timer);
  }, []);

  async function markAsRead(id: number) {
    try {
      setWorkingId(id);
      await api.post(`/notifications/${id}/read/`);
      await loadNotifications();
    } catch {
      setError('Не удалось отметить уведомление прочитанным.');
    } finally {
      setWorkingId(null);
    }
  }

  async function markAllAsRead() {
    try {
      setMarkingAll(true);
      await api.post('/notifications/mark-all-read/');
      await loadNotifications();
    } catch {
      setError('Не удалось отметить все уведомления прочитанными.');
    } finally {
      setMarkingAll(false);
    }
  }

  const unreadCount = notifications.filter((item) => !item.is_read).length;

  return (
    <section className="notifications-page" style={{ color: 'var(--ink)' }}>
      <div className="welcome-block">
        <span className="eyebrow">АННОНА СЕРВИС</span>
        <h1>Уведомления</h1>
        <p>Важные сообщения о состоянии ваших заказов и доставок.</p>
      </div>

      {error && (
        <div role="alert" style={{ ...cardStyle, color: '#a12b2b', background: '#fff5f5' }}>
          {error}
        </div>
      )}

      {!loading && notifications.length > 0 && unreadCount > 0 && (
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, marginBottom: 16, flexWrap: 'wrap' }}>
          <span style={{ color: 'var(--ink-muted)' }}>
            Непрочитанных уведомлений: <strong>{unreadCount}</strong>
          </span>
          <button type="button" style={buttonStyle} onClick={() => void markAllAsRead()} disabled={markingAll}>
            {markingAll ? 'Обработка…' : 'Прочитать все'}
          </button>
        </div>
      )}

      {loading ? (
        <div style={cardStyle}>Загружаем уведомления…</div>
      ) : notifications.length === 0 ? (
        <div style={{ ...cardStyle, textAlign: 'center', padding: 36 }}>
          <div style={{ fontSize: 30, marginBottom: 10 }}>🔔</div>
          <h2 style={{ margin: '0 0 8px' }}>Пока нет уведомлений</h2>
          <p style={{ margin: 0, color: 'var(--ink-muted)' }}>
            Здесь появятся сообщения, если изменится ситуация с вашей доставкой.
          </p>
        </div>
      ) : (
        notifications.map((item) => (
          <article
            key={item.id}
            style={{
              ...cardStyle,
              borderColor: item.is_read ? 'var(--border-cool)' : '#c5d8f6',
              background: item.is_read ? '#fff' : 'var(--surface-cool)',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 12, flexWrap: 'wrap' }}>
              <div style={{ minWidth: 0, flex: 1 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', marginBottom: 8 }}>
                  <h2 style={{ margin: 0, fontSize: 17 }}>{item.title}</h2>
                  {!item.is_read && (
                    <span style={{ borderRadius: 999, padding: '3px 8px', background: 'var(--accent-soft)', color: 'var(--accent)', fontSize: 12, fontWeight: 700 }}>
                      Новое
                    </span>
                  )}
                </div>
                <p style={{ margin: '0 0 10px', lineHeight: 1.55 }}>{item.message}</p>
                <span style={{ color: '#61738c', fontSize: 13 }}>
                  {new Date(item.created_at).toLocaleString('ru-RU')}{item.delivery_reference ? ` · ${item.delivery_reference}` : ''}
                </span>
              </div>
              {!item.is_read && (
                <button
                  type="button"
                  style={{ ...buttonStyle, opacity: workingId === item.id ? 0.65 : 1 }}
                  onClick={() => void markAsRead(item.id)}
                  disabled={workingId === item.id || markingAll}
                >
                  {workingId === item.id ? 'Сохраняем…' : 'Прочитано'}
                </button>
              )}
            </div>
          </article>
        ))
      )}
    </section>
  );
}
