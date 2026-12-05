import { api } from '../api';
import type {
  ChangeOrderStatusData,
  Order,
  OrderFilters,
} from '../types/orders';
import type { CreateOrderData } from '../types/menu';

export async function getOrders(filters: OrderFilters = {}): Promise<Order[]> {
  const params: Record<string, string> = {};

  if (filters.date) {
    params.date = filters.date;
  }

  if (filters.status) {
    params.status = filters.status;
  }

  if (filters.office_id) {
    params.office_id = filters.office_id;
  }

  const response = await api.get<Order[]>('/orders/', { params });
  return response.data;
}

export async function getOrder(id: number): Promise<Order> {
  const response = await api.get<Order>(`/orders/${id}/`);
  return response.data;
}

export async function createOrder(data: CreateOrderData): Promise<Order> {
  const response = await api.post<Order>('/orders/', data);
  return response.data;
}

export async function changeOrderStatus(
  id: number,
  data: ChangeOrderStatusData,
): Promise<Order> {
  const response = await api.post<Order>(`/orders/${id}/status/`, data);
  return response.data;
}

export async function cancelOrder(id: number): Promise<void> {
  await api.delete(`/orders/${id}/`);
}

export async function updateOrderComment(id: number, comment: string): Promise<Order> {
  const response = await api.patch<Order>(`/orders/${id}/`, { comment });
  return response.data;
}
