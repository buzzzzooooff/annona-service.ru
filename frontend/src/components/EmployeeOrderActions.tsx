import { useId, useState } from 'react';
import { getApiErrorMessage } from '../api';
import { cancelOrder, updateOrderComment } from '../api/ordersApi';
import type { Order } from '../types/orders';
import InlineConfirmation from './InlineConfirmation';
import './EmployeeOrderActions.css';

export default function EmployeeOrderActions({ order, onChange }: { order: Order; onChange: (value: Order) => void }) {
  const commentId = useId();
  const [mode, setMode] = useState<'comment' | 'cancel'>();
  const [draft, setDraft] = useState(order.comment);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  async function save() {
    setBusy(true);
    setError('');
    try {
      if (mode === 'cancel') {
        await cancelOrder(order.id);
        onChange({ ...order, status: 'cancelled' });
      } else {
        onChange(await updateOrderComment(order.id, draft));
        setNotice('Комментарий сохранён.');
      }
      setMode(undefined);
    } catch (failure) {
      setError(getApiErrorMessage(failure, mode === 'cancel' ? 'Не удалось отменить заказ.' : 'Не удалось сохранить комментарий.'));
    } finally {
      setBusy(false);
    }
  }

  return <div className="employee-order-actions">
    {mode !== 'comment' && order.comment && <div className="employee-order-comment">
      <strong>Комментарий к заказу</strong>
      <p>{order.comment}</p>
    </div>}
    {order.status === 'new' && <>
      {!mode && <div className="employee-order-buttons">
        <button type="button" className="orders-reset-button" onClick={() => {
          setDraft(order.comment); setMode('comment'); setNotice('');
        }}>{order.comment ? 'Изменить комментарий' : 'Добавить комментарий'}</button>
        <button type="button" className="order-cancel-button" onClick={() => {
          setMode('cancel'); setNotice('');
        }}>Отменить заказ</button>
      </div>}
      {mode === 'comment' && <form onSubmit={(event) => { event.preventDefault(); void save(); }}>
        <label htmlFor={commentId}>Комментарий к заказу</label>
        <textarea id={commentId} rows={3} maxLength={2000} value={draft} disabled={busy}
          onChange={(event) => setDraft(event.target.value)} />
        <div className="employee-order-buttons">
          <button type="submit" className="order-primary-button" disabled={busy || draft.trim() === order.comment}>Сохранить</button>
          <button type="button" className="orders-reset-button" disabled={busy} onClick={() => { setMode(undefined); setError(''); }}>Закрыть</button>
        </div>
      </form>}
      {mode === 'cancel' && <InlineConfirmation message={`Отменить заказ №${order.id}?`} action="Подтвердить отмену"
        confirm={() => void save()} cancel={() => { setMode(undefined); setError(''); }} busy={busy} />}
    </>}
    {notice && <p className="employee-order-notice" role="status">{notice}</p>}
    {error && <p className="orders-alert orders-alert-error" role="alert">{error}</p>}
  </div>;
}
