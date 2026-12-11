import { useOfficeScope } from '../officeScope';
import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { api, getApiErrorMessage } from '../api';
import { useAuth } from '../auth';

type FeedbackType = 'complaint' | 'suggestion' | 'question';
type FeedbackStatus = 'new' | 'in_progress' | 'waiting' | 'resolved' | 'closed';

interface FeedbackComment {
  id: number;
  author_name: string;
  message: string;
  is_internal: boolean;
  created_at: string;
}

interface FeedbackHistory {
  id: number;
  old_status: FeedbackStatus | '';
  new_status: FeedbackStatus;
  changed_by_name: string;
  comment: string;
  created_at: string;
}

interface FeedbackItem {
  id: number;
  office: number;
  feedback_type: FeedbackType;
  status: FeedbackStatus;
  subject: string;
  message: string;
  employee_name?: string;
  assigned_operator_name?: string | null;
  comments: FeedbackComment[];
  status_history: FeedbackHistory[];
  created_at: string;
  updated_at?: string;
}

const typeLabels: Record<FeedbackType, string> = {
  complaint: 'Жалоба',
  suggestion: 'Предложение',
  question: 'Вопрос',
};

const statusLabels: Record<FeedbackStatus, string> = {
  new: 'Новое',
  in_progress: 'В работе',
  waiting: 'Ожидает ответа',
  resolved: 'Решено',
  closed: 'Закрыто',
};

const transitions: Record<FeedbackStatus, FeedbackStatus[]> = {
  new: ['in_progress', 'closed'],
  in_progress: ['waiting', 'resolved', 'closed'],
  waiting: ['in_progress', 'resolved', 'closed'],
  resolved: ['in_progress', 'closed'],
  closed: [],
};

const cardStyle = {
  background: '#fff',
  border: '1px solid var(--border-cool)',
  borderRadius: 'var(--workspace-panel-radius, 14px)',
  boxShadow: 'var(--workspace-panel-shadow, none)',
  padding: 20,
  marginBottom: 16,
} as const;

const inputStyle = {
  width: '100%',
  boxSizing: 'border-box' as const,
  padding: '12px 14px',
  border: '1px solid var(--border-cool)',
  borderRadius: 9,
  font: 'inherit',
  background: 'var(--workspace-field-background, #fff)',
};

const buttonStyle = {
  padding: '11px 17px',
  border: 0,
  borderRadius: 9,
  background: 'var(--accent)',
  color: '#fff',
  fontWeight: 600,
  cursor: 'pointer',
};

function dateLabel(value: string) {
  return new Date(value).toLocaleString('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}


export default function FeedbackPage() {
  const { user } = useAuth();
  const { officeId } = useOfficeScope();
  const isEmployee = user?.role === 'employee';
  const canManage = user?.role === 'operator' || user?.role === 'superadmin';

  const [view, setView] = useState<'active' | 'archive' | 'complaints' | 'suggestions'>('active');
  const [feedback, setFeedback] = useState<FeedbackItem[]>([]);
  const [feedbackType, setFeedbackType] = useState<FeedbackType>('question');
  const [subject, setSubject] = useState('');
  const [message, setMessage] = useState('');
  const [reply, setReply] = useState<Record<number, string>>({});
  const [internal, setInternal] = useState<Record<number, boolean>>({});
  const [nextStatus, setNextStatus] = useState<Record<number, FeedbackStatus>>({});
  const [expanded, setExpanded] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const displayedFeedback = feedback.filter((item) => {
    if (officeId && String(item.office) !== officeId) return false;
    if (view === 'suggestions') return item.feedback_type === 'suggestion';
    const complete = item.status === 'resolved' || item.status === 'closed';
    return view === 'complaints' ? item.feedback_type === 'complaint' : view === 'archive' ? complete : !complete;
  });

  const loadFeedback = useCallback(async () => {
    try {
      setError('');
      const response = await api.get<FeedbackItem[]>('/feedback/');
      setFeedback(response.data);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Не удалось загрузить обращения.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadFeedback();
  }, [loadFeedback]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!isEmployee || !subject.trim() || !message.trim()) return;

    try {
      setSubmitting(true);
      setError('');
      setSuccess('');

      await api.post('/feedback/', {
        feedback_type: feedbackType,
        subject: subject.trim(),
        message: message.trim(),
      });

      setSubject('');
      setMessage('');
      setFeedbackType('question');
      setSuccess('Обращение успешно отправлено.');
      await loadFeedback();
    } catch (err) {
      setError(getApiErrorMessage(err, 'Не удалось отправить обращение.'));
    } finally {
      setSubmitting(false);
    }
  }

  async function sendComment(item: FeedbackItem) {
    const text = (reply[item.id] || '').trim();
    if (!text) return;

    try {
      setBusyId(item.id);
      setError('');
      setSuccess('');

      await api.post(`/feedback/${item.id}/comments/`, {
        message: text,
        is_internal: canManage && Boolean(internal[item.id]),
      });

      setReply((current) => ({ ...current, [item.id]: '' }));
      setSuccess(internal[item.id]
        ? 'Внутренняя заметка добавлена.'
        : 'Ответ отправлен.');
      await loadFeedback();
    } catch (err) {
      setError(getApiErrorMessage(err, 'Не удалось отправить сообщение.'));
    } finally {
      setBusyId(null);
    }
  }

  async function changeStatus(item: FeedbackItem) {
    const status = nextStatus[item.id];
    if (!status) return;

    try {
      setBusyId(item.id);
      setError('');
      setSuccess('');

      await api.post(`/feedback/${item.id}/status/`, { status });
      setSuccess('Статус обращения обновлён.');
      await loadFeedback();
    } catch (err) {
      setError(getApiErrorMessage(err, 'Не удалось изменить статус.'));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <section className="feedback-page" style={{ color: 'var(--ink)' }}>
      <div className="welcome-block">
        <span className="eyebrow">АННОНА СЕРВИС</span>
        <h1>Обратная связь</h1>
        <p>
          {isEmployee
            ? 'Ваши обращения, ответы службы поддержки и история рассмотрения.'
            : 'Обращения сотрудников. Здесь можно отвечать и управлять их статусами.'}
        </p>
      </div>

      {error && (
        <div role="alert" style={{
          ...cardStyle, color: '#a12b2b',
          background: '#fff5f5', borderColor: '#f0cccc',
        }}>
          {error}
        </div>
      )}

      {success && (
        <div role="status" style={{
          ...cardStyle, color: '#27633a',
          background: '#f1f8f1', borderColor: '#cfe5d1',
        }}>
          {success}
        </div>
      )}

      {isEmployee && (
        <form className="feedback-create" style={cardStyle} onSubmit={handleSubmit}>
          <h2 style={{ marginTop: 0 }}>Новое обращение</h2>

          <label htmlFor="feedback-type">Тип обращения</label>
          <select
            id="feedback-type"
            value={feedbackType}
            onChange={(e) => setFeedbackType(e.target.value as FeedbackType)}
            style={{ ...inputStyle, margin: '8px 0 16px' }}
            disabled={submitting}
          >
            <option value="question">Вопрос</option>
            <option value="suggestion">Предложение</option>
            <option value="complaint">Жалоба</option>
          </select>

          <label htmlFor="feedback-subject">Тема</label>
          <input
            id="feedback-subject"
            value={subject}
            onChange={(e) => setSubject(e.target.value)}
            placeholder="Краткая тема обращения"
            maxLength={200}
            required
            disabled={submitting}
            style={{ ...inputStyle, margin: '8px 0 16px' }}
          />

          <label htmlFor="feedback-message">Сообщение</label>
          <textarea
            id="feedback-message"
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            placeholder="Подробно опишите вопрос или проблему"
            rows={5}
            maxLength={10000}
            required
            disabled={submitting}
            style={{ ...inputStyle, margin: '8px 0 16px', resize: 'none' }}
          />

          <button type="submit" disabled={submitting} style={{
            ...buttonStyle, opacity: submitting ? 0.6 : 1,
          }}>
            {submitting ? 'Отправка...' : 'Отправить обращение'}
          </button>
        </form>
      )}

      <div className="feedback-list-panel" style={cardStyle}>
        <div style={{
          display: 'flex', justifyContent: 'space-between',
          alignItems: 'center', flexWrap: 'wrap', gap: 12,
        }}>
          <div>
            <h2 style={{ margin: 0 }}>Список обращений</h2>
            <p style={{ color: 'var(--ink-muted)', marginBottom: 0 }}>
              Всего: {displayedFeedback.length}
            </p>
          </div>
          <button
            type="button"
            onClick={() => void loadFeedback()}
            style={{ ...buttonStyle, background: 'var(--accent-soft)', color: 'var(--accent)' }}
          >
            Обновить
          </button>
        </div>

        <nav className="settings-tabs" aria-label="Обращения">
          <button type="button" className={view === 'active' ? 'active' : ''} onClick={() => setView('active')}>Текущие</button>
          <button type="button" className={view === 'archive' ? 'active' : ''} onClick={() => setView('archive')}>Архив</button>
          {user?.role === 'superadmin' && <button type="button" className={view === 'complaints' ? 'active' : ''} onClick={() => setView('complaints')}>Жалобы</button>}
          {user?.role === 'superadmin' && <button type="button" className={view === 'suggestions' ? 'active' : ''} onClick={() => setView('suggestions')}>Предложения</button>}
        </nav>

        {loading ? (
          <p>Загрузка обращений...</p>
        ) : displayedFeedback.length === 0 ? (
          <p style={{ color: 'var(--ink-muted)' }}>Обращений пока нет.</p>
        ) : (
          <div style={{ marginTop: 12 }}>
            {displayedFeedback.map((item) => {
              const isOpen = expanded === item.id;
              const allowed = transitions[item.status] || [];

              return (
                <article key={item.id} style={{
                  borderTop: '1px solid #e9eff7',
                  padding: '18px 0',
                }}>
                  <button
                    type="button"
                    onClick={() => setExpanded(isOpen ? null : item.id)}
                    style={{
                      display: 'flex', width: '100%', gap: 12,
                      alignItems: 'center', justifyContent: 'space-between',
                      border: 0, background: 'transparent', padding: 0,
                      textAlign: 'left', cursor: 'pointer', color: 'inherit',
                    }}
                  >
                    <span style={{ minWidth: 0 }}>
                      <strong style={{ display: 'block' }}>{item.subject}</strong>
                      <span style={{ color: 'var(--ink-muted)', fontSize: 13 }}>
                        #{item.id} · {typeLabels[item.feedback_type]} · {dateLabel(item.created_at)}
                      </span>
                    </span>
                    <span style={{
                      flexShrink: 0, padding: '6px 10px',
                      borderRadius: 20, background: 'var(--accent-soft)', fontSize: 13,
                    }}>
                      {statusLabels[item.status]}
                    </span>
                  </button>

                  {isOpen && (
                    <div style={{ marginTop: 18 }}>
                      {item.employee_name && (
                        <p style={{ color: 'var(--ink-muted)', fontSize: 13 }}>
                          Сотрудник: {item.employee_name}
                        </p>
                      )}

                      <div style={{
                        background: 'var(--surface-cool)', borderRadius: 10,
                        padding: 14, whiteSpace: 'pre-wrap', lineHeight: 1.6,
                      }}>
                        {item.message}
                      </div>

                      {item.assigned_operator_name && (
                        <p style={{ color: 'var(--ink-muted)', fontSize: 13 }}>
                          Ответственный: {item.assigned_operator_name}
                        </p>
                      )}

                      {canManage && allowed.length > 0 && (
                        <div style={{
                          display: 'flex', gap: 10, flexWrap: 'wrap',
                          alignItems: 'center', marginTop: 18,
                        }}>
                          <select
                            aria-label="Новый статус"
                            value={nextStatus[item.id] || ''}
                            onChange={(e) => setNextStatus((current) => ({
                              ...current,
                              [item.id]: e.target.value as FeedbackStatus,
                            }))}
                            style={{ ...inputStyle, width: 'auto', minWidth: 180 }}
                          >
                            <option value="">Изменить статус...</option>
                            {allowed.map((status) => (
                              <option key={status} value={status}>
                                {statusLabels[status]}
                              </option>
                            ))}
                          </select>
                          <button
                            type="button"
                            disabled={!nextStatus[item.id] || busyId === item.id}
                            onClick={() => void changeStatus(item)}
                            style={{
                              ...buttonStyle,
                              opacity: !nextStatus[item.id] || busyId === item.id ? 0.5 : 1,
                            }}
                          >
                            Сохранить статус
                          </button>
                        </div>
                      )}

                      <h3 style={{ margin: '22px 0 12px' }}>Переписка</h3>

                      {item.comments.length === 0 ? (
                        <p style={{ color: 'var(--ink-muted)' }}>Сообщений пока нет.</p>
                      ) : (
                        <div style={{ display: 'grid', gap: 10 }}>
                          {item.comments.map((comment) => (
                            <div key={comment.id} style={{
                              padding: 13, borderRadius: 10,
                              background: comment.is_internal ? '#fff7e8' : 'var(--surface-cool)',
                              border: comment.is_internal ? '1px solid #f0dfb8' : '1px solid #e9eff7',
                            }}>
                              <div style={{
                                display: 'flex', justifyContent: 'space-between',
                                flexWrap: 'wrap', gap: 8, fontSize: 13,
                                color: 'var(--ink-muted)',
                              }}>
                                <strong>{comment.author_name}</strong>
                                <span>{dateLabel(comment.created_at)}</span>
                              </div>
                              {comment.is_internal && (
                                <strong style={{ color: '#9a6b16', fontSize: 12 }}>
                                  ВНУТРЕННЯЯ ЗАМЕТКА
                                </strong>
                              )}
                              <p style={{ whiteSpace: 'pre-wrap', marginBottom: 0 }}>
                                {comment.message}
                              </p>
                            </div>
                          ))}
                        </div>
                      )}

                      {(canManage || (isEmployee && item.status !== 'closed')) && (
                        <div style={{ marginTop: 18 }}>
                          <label htmlFor={`reply-${item.id}`}>
                            {canManage ? 'Ответ или комментарий' : 'Ваш ответ'}
                          </label>
                          <textarea
                            id={`reply-${item.id}`}
                            value={reply[item.id] || ''}
                            onChange={(e) => setReply((current) => ({
                              ...current, [item.id]: e.target.value,
                            }))}
                            rows={3}
                            maxLength={10000}
                            placeholder="Напишите сообщение..."
                            style={{ ...inputStyle, margin: '8px 0' }}
                          />

                          {canManage && (
                            <label style={{
                              display: 'flex', alignItems: 'center',
                              gap: 8, marginBottom: 12, fontSize: 14,
                            }}>
                              <input
                                type="checkbox"
                                checked={Boolean(internal[item.id])}
                                onChange={(e) => setInternal((current) => ({
                                  ...current, [item.id]: e.target.checked,
                                }))}
                              />
                              Внутренняя заметка (не видна сотруднику)
                            </label>
                          )}

                          <button
                            type="button"
                            disabled={!(reply[item.id] || '').trim() || busyId === item.id}
                            onClick={() => void sendComment(item)}
                            style={{
                              ...buttonStyle,
                              opacity: !(reply[item.id] || '').trim() || busyId === item.id ? 0.5 : 1,
                            }}
                          >
                            {busyId === item.id ? 'Отправка...' :
                              internal[item.id] && canManage ? 'Добавить заметку' : 'Отправить ответ'}
                          </button>
                        </div>
                      )}

                      <h3 style={{ margin: '24px 0 12px' }}>История статусов</h3>
                      {item.status_history.length === 0 ? (
                        <p style={{ color: 'var(--ink-muted)' }}>История пока пуста.</p>
                      ) : (
                        <div style={{ display: 'grid', gap: 10 }}>
                          {item.status_history.map((entry) => (
                            <div key={entry.id} style={{
                              borderLeft: '3px solid var(--border-cool)',
                              padding: '4px 0 4px 12px',
                            }}>
                              <strong>
                                {entry.old_status
                                  ? `${statusLabels[entry.old_status]} → `
                                  : ''}
                                {statusLabels[entry.new_status]}
                              </strong>
                              <div style={{ color: 'var(--ink-muted)', fontSize: 13 }}>
                                {entry.changed_by_name} · {dateLabel(entry.created_at)}
                              </div>
                              {entry.comment && <p>{entry.comment}</p>}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </article>
              );
            })}
          </div>
        )}
      </div>
    </section>
  );
}
