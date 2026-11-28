export interface DailyLimit {
  id: number;
  organization: number;
  organization_name: string;
  amount: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface OfficeOption {
  id: number;
  name: string;
  city: string;
  organization: number;
  organization_name?: string;
}

export interface WeeklySchedule {
  id: number;
  office: number;
  weekday: number;
  is_working_day: boolean;
  order_open_time: string | null;
  order_close_time: string | null;
  planned_delivery_time: string | null;
}

export interface ScheduleException {
  id: number;
  office: number;
  date: string;
  exception_type: 'holiday' | 'day_off' | 'special';
  is_working_day: boolean;
  order_open_time: string | null;
  order_close_time: string | null;
  planned_delivery_time: string | null;
  comment: string;
}

export interface SettingsOrganization {
  id: number;
  name: string;
}