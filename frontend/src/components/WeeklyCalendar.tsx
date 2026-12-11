import { ChevronLeft, ChevronRight } from 'lucide-react';
import './WeeklyCalendar.css';

export function isoDate(date: Date) {
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

export function dateLabel(date: string, options: Intl.DateTimeFormatOptions) {
  return new Date(`${date}T12:00`).toLocaleDateString('ru-RU', options);
}

export const fullDate = { day: 'numeric', month: 'long', year: 'numeric' } as const;

function shiftDate(date: string, days: number) {
  const local = new Date(`${date}T12:00`);
  local.setDate(local.getDate() + days);
  return isoDate(local);
}

export default function WeeklyCalendar({
  date, onChange, caption, disabled = false, label = 'Дата доставки',
}: {
  date: string;
  onChange: (date: string) => void;
  caption: (date: string) => string | { text: string; shortText?: string; tone?: 'past' | 'available' | 'draft' };
  disabled?: boolean;
  label?: string;
}) {
  const monday = shiftDate(date, -((new Date(`${date}T12:00`).getDay() + 6) % 7));
  const week = Array.from({ length: 7 }, (_, index) => shiftDate(monday, index));
  const selected = caption(date);
  const selectedCaption = typeof selected === 'string' ? selected : selected.text;

  return (
    <section className="weekly-calendar" aria-label={label}>
      <div className="weekly-calendar-header">
        <div className="weekly-calendar-controls">
          <button type="button" aria-label="Предыдущая неделя" disabled={disabled}
            onClick={() => onChange(shiftDate(date, -7))}><ChevronLeft size={18} aria-hidden="true" /></button>
          <strong>{dateLabel(week[0], { day: 'numeric', month: 'short' })} — {dateLabel(week[6], fullDate)}</strong>
          <button type="button" aria-label="Следующая неделя" disabled={disabled}
            onClick={() => onChange(shiftDate(date, 7))}><ChevronRight size={18} aria-hidden="true" /></button>
        </div>
        <label>{label}<input type="date" value={date} disabled={disabled} onChange={(event) => {
          if (event.target.value) onChange(event.target.value);
        }} /></label>
      </div>
      <div className="weekly-calendar-days">
        {week.map((day) => {
          const entry = caption(day);
          const label = typeof entry === 'string' ? entry : entry.text;
          const shortText = typeof entry === 'string' ? undefined : entry.shortText;
          return (
            <button type="button" key={day} disabled={disabled} aria-pressed={day === date}
              aria-label={[dateLabel(day, fullDate), label.trim()].filter(Boolean).join(', ')} onClick={() => onChange(day)}>
              <span>{dateLabel(day, { weekday: 'short' })}</span>
              <strong>{dateLabel(day, { day: 'numeric' })}</strong>
              {label.trim() && <small data-tone={typeof entry === 'string' ? undefined : entry.tone}>
                {shortText ? <><span className="calendar-caption-full">{label}</span>
                  <span className="calendar-caption-short">{shortText}</span></> : label}
              </small>}
            </button>
          );
        })}
      </div>
      {selectedCaption.trim() && <p className="weekly-mobile-caption" aria-hidden="true">
        <strong>{dateLabel(date, { day: 'numeric', month: 'long' })}</strong>
        <span data-tone={typeof selected === 'string' ? undefined : selected.tone}>{selectedCaption}</span>
      </p>}
    </section>
  );
}
