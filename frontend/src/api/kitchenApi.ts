import { api } from '../api';

export interface KitchenProduct {
  id: number;
  organization_product_id: number;
  product_name: string;
  organization_name: string;
  office_id?: number | null;
  office_name?: string | null;
  price: string;
  is_active: boolean;
}

export interface KitchenProductsResponse {
  kitchen: { id: number; name: string };
  items: KitchenProduct[];
}

export interface StockHistoryEntry {
  id: number;
  action: string;
  action_label: string;
  quantity: number;
  prepared_after: number;
  reserved_after: number;
  comment: string;
  created_at: string;
  changed_by: string | null;
}

export interface KitchenStockItem {
  kitchen_product_id: number;
  organization_product_id: number;
  product_name: string;
  organization_name: string;
  office_name?: string | null;
  price: string;
  stock_id: number | null;
  prepared_quantity: number;
  reserved_quantity: number;
  available_quantity: number;
  is_prepared: boolean;
  history: StockHistoryEntry[];
}

export interface KitchenStockResponse {
  kitchen: { id: number; name: string };
  date: string;
  items: KitchenStockItem[];
}

export async function getKitchenProducts(
  kitchenId?: number,
): Promise<KitchenProductsResponse> {
  const response = await api.get<KitchenProductsResponse>(
    '/menus/kitchen-products/',
    { params: kitchenId ? { kitchen_id: kitchenId } : {} },
  );
  return response.data;
}

export async function assignKitchenProduct(data: {
  kitchen_id: number;
  organization_product_id: number;
  is_active: boolean;
}): Promise<void> {
  await api.post('/menus/kitchen-products/', data);
}

export async function getKitchenStock(date: string): Promise<KitchenStockResponse> {
  const response = await api.get<KitchenStockResponse>('/menus/kitchen-stock/', {
    params: { date },
  });
  return response.data;
}

export async function updateKitchenStock(data: {
  kitchen_product_id: number;
  date: string;
  prepared_quantity?: number;
  add_quantity?: number;
  comment?: string;
}): Promise<void> {
  await api.post('/menus/kitchen-stock/', data);
}
