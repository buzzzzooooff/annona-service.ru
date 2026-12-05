import { useEffect, useRef } from 'react';

export default function InlineConfirmation({ message, action, confirm, cancel, busy }: {
  message: string; action: string; confirm: () => void; cancel: () => void; busy?: boolean;
}) {
  const panel = useRef<HTMLDivElement>(null);
  useEffect(() => { panel.current?.scrollIntoView({ block: 'nearest' }); }, []);
  return <div ref={panel} className="inline-confirmation" role="status">
    <p>{message}</p>
    <div>
      <button type="button" className="orders-reset-button" disabled={busy} onClick={cancel}>Отмена</button>
      <button type="button" className="order-primary-button" disabled={busy} onClick={confirm}>{action}</button>
    </div>
  </div>;
}
