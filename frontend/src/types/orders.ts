export type OrderStatus =
  | 'new'
  | 'accepted'
  | 'preparing'
  | 'packing'
  | 'ready'
  | 'on_the_way'
  | 'arrived'
  | 'cancelled';

export interface OrderItem {
  id: number;
  menu_item: number;
  product_name: string;
  photo: string | null;
  is_halal: boolean;
  price: string;
  quantity: number;
  is_unavailable: boolean;
  subtotal: string;
}

export interface OrderStatusHistory {
  id: number;
  old_status: OrderStatus | '';
  new_status: OrderStatus;
  changed_by: number | null;
  changed_by_name: string | null;
  comment: string;
  created_at: string;
}

export interface Order {
  id: number;
  employee: number;
  employee_name: string;
  organization: number;
  organization_name: string;
  office: number;
  office_name: string;
  menu: number;
  menu_title: string;
  order_date: string;
  status: OrderStatus;
  can_restore_delivery_status?: boolean;
  total_amount: string;
  comment: string;
  items: OrderItem[];
  status_history: OrderStatusHistory[];
  created_at: string;
  updated_at: string;
}

export interface OrderFilters {
  date?: string;
  status?: OrderStatus | '';
  office_id?: string;
}

export interface ChangeOrderStatusData {
  status: OrderStatus;
  comment?: string;
}
