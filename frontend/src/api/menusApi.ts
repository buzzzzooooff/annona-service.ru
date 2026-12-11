
import { api } from '../api';

export interface MenuItem {
  id: number;
  organization_product: number;
  product_name: string;
  category_name: string | null;
  photo: string | null;
  ingredients: string | null;
  allergens: string | null;
  price: string | number;
  stock_quantity: number | null;
  is_available: boolean;
  is_halal: boolean;
  weight_grams: number | null;
  energy_kcal: number | null;
}

export interface Menu {
  id: number;
  organization: number;
  date: string;
  title: string | null;
  is_published: boolean;
  checkout_revision: string;
  budget: { amount: number | string; remaining: number | string } | null;
  created_at: string;
  items: MenuItem[];
  schedule: {
    state: 'open' | 'upcoming' | 'closed' | 'unconfigured';
    timezone: string;
    server_now?: string;
    opens_at?: string | null;
    closes_at?: string | null;
    delivery_at?: string | null;
  } | null;
}

export interface CreateOrderItem {
  menu_item_id: number;
  quantity: number;
}

export interface CreatedOrder {
  id: number;
  order_date: string;
  status: string;
  total_amount: string;
}

export async function getEmployeeMenus(): Promise<Menu[]> {
  const response = await api.get<Menu[]>('/menus/');
  return response.data;
}

export async function createEmployeeOrder(
  menuId: number,
  revision: string,
  items: CreateOrderItem[],
  comment: string,
): Promise<CreatedOrder> {
  const response = await api.post<CreatedOrder>('/orders/', {
    menu_id: menuId,
    checkout_revision: revision,
    items,
    comment,
  });

  return response.data;
}
