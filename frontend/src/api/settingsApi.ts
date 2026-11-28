import { api } from '../api';
import type {
  DailyLimit,
  WeeklySchedule,
  ScheduleException,
} from '../types/settings';

export async function getDailyLimits(): Promise<DailyLimit[]> {
  const response = await api.get('/limits/');
  return response.data;
}

export async function createDailyLimit(data: {
  organization: number;
  amount: string;
  is_active: boolean;
}) {
  return api.post('/limits/', data);
}

export async function updateDailyLimit(
  id: number,
  data: Partial<DailyLimit>,
) {
  return api.patch(`/limits/${id}/`, data);
}

export async function deleteDailyLimit(id: number) {
  return api.delete(`/limits/${id}/`);
}

export async function getWeeklySchedules(
  officeId?: number,
): Promise<WeeklySchedule[]> {
  const response = await api.get('/schedules/weekly/', {
    params: officeId ? { office_id: officeId } : {},
  });
  return response.data;
}

export async function createWeeklySchedule(
  data: Omit<WeeklySchedule, 'id'>,
) {
  return api.post('/schedules/weekly/', data);
}

export async function updateWeeklySchedule(
  id: number,
  data: Partial<WeeklySchedule>,
) {
  return api.patch(`/schedules/weekly/${id}/`, data);
}

export async function deleteWeeklySchedule(id: number) {
  return api.delete(`/schedules/weekly/${id}/`);
}

export async function getScheduleExceptions(
  officeId?: number,
): Promise<ScheduleException[]> {
  const response = await api.get('/schedules/exceptions/', {
    params: officeId ? { office_id: officeId } : {},
  });
  return response.data;
}

export async function createScheduleException(
  data: Omit<ScheduleException, 'id'>,
) {
  return api.post('/schedules/exceptions/', data);
}

export async function updateScheduleException(
  id: number,
  data: Partial<ScheduleException>,
) {
  return api.patch(`/schedules/exceptions/${id}/`, data);
}

export async function deleteScheduleException(id: number) {
  return api.delete(`/schedules/exceptions/${id}/`);
}