import { api } from '../api';
import type {
  ChangeDeliveryStatusData,
  CreateDeliveryData,
  Delivery,
  DeliveryFilters,
  DeliveryOptions,
} from '../types/deliveries';

export async function getDeliveryOptions(): Promise<DeliveryOptions> {
  const response = await api.get<DeliveryOptions>('/deliveries/options/');
  return response.data;
}

export async function getDeliveries(
  filters: DeliveryFilters = {},
): Promise<Delivery[]> {
  const params: Record<string, string> = {};

  if (filters.date) params.date = filters.date;
  if (filters.status) params.status = filters.status;
  if (filters.office) params.office = filters.office;

  const response = await api.get<Delivery[]>('/deliveries/', { params });
  return response.data;
}

export async function createDelivery(
  data: CreateDeliveryData,
): Promise<Delivery> {
  const response = await api.post<Delivery>('/deliveries/', data);
  return response.data;
}

export async function changeDeliveryStatus(
  id: number,
  data: ChangeDeliveryStatusData,
): Promise<Delivery> {
  const response = await api.post<Delivery>(
    `/deliveries/${id}/status/`,
    data,
  );
  return response.data;
}

export async function updateDeliveryPlannedArrival(
  id: number,
  plannedArrival: string,
): Promise<Delivery> {
  const response = await api.patch<Delivery>(
    `/deliveries/${id}/planned-arrival/`,
    { planned_arrival: plannedArrival },
  );
  return response.data;
}

export async function getDelivery(id: number): Promise<Delivery> {
  const response = await api.get<Delivery>(`/deliveries/${id}/`);
  return response.data;
}
