import { useState } from 'react';
import WeeklyCalendar, { isoDate } from './WeeklyCalendar';

export default function DateField({ value, onChange, label, required }: {
  value: string; onChange: (date: string) => void; label: string; required?: boolean;
}) {
  const [open, setOpen] = useState(false);
  return <div>
    <label>{label}<input type="date" value={value} onChange={(event) => onChange(event.target.value)} required={required} /></label>
    <button className="orders-reset-button" type="button" aria-expanded={open} onClick={() => setOpen(!open)}>
      {open ? 'Свернуть календарь' : 'Календарь'}
    </button>
    {open && <WeeklyCalendar date={value || isoDate(new Date())}
      onChange={onChange} caption={(day) => day === value ? 'Выбрано' : ''} label={label} />}
  </div>;
}
