export type DeliveryStatus =
  | 'planned'
  | 'preparing'
  | 'ready'
  | 'on_the_way'
  | 'delayed'
  | 'arrived'
  | 'cancelled';

export interface DeliveryOffice {
  id: number;
  name: string;
  city: string;
  address: string;
  timezone: string;
}

export interface DeliveryOrganization {
  id: number;
  name: string;
  offices: DeliveryOffice[];
}

export interface DeliveryOptions {
  kitchen: {
    id: number;
    name: string;
  };
  organizations: DeliveryOrganization[];
}

export interface DeliveryPackage {
  id: number;
  order: number;
  order_number: number;
  order_status: import('./orders').OrderStatus;
  employee_name: string;
  package_number: number;
  is_active: boolean;
}

export interface DeliveryStatusHistory {
  id: number;
  old_status: DeliveryStatus | '';
  new_status: DeliveryStatus;
  changed_by: number | null;
  comment: string;
  created_at: string;
}

export interface Delivery {
  id: number;
  kitchen: number;
  organization: number;
  office: number;
  office_timezone: string;
  office_name: string;
  reference: string;
  delivery_date: string;
  planned_arrival: string;
  actual_departure: string | null;
  actual_arrival: string | null;
  courier_name: string;
  courier_phone: string;
  status: DeliveryStatus;
  delay_reason: string;
  package_count: number;
  packages: DeliveryPackage[];
  status_history: DeliveryStatusHistory[];
  created_at: string;
}

export interface DeliveryFilters {
  date?: string;
  status?: DeliveryStatus | '';
  office?: string;
}

export interface CreateDeliveryData {
  kitchen_id: number;
  organization_id: number;
  office_id: number;
  delivery_date: string;
  planned_arrival?: string;
  append?: boolean;
  order_ids: number[];
}

export interface ChangeDeliveryStatusData {
  status: DeliveryStatus;
  prepare_orders?: boolean;
  undo?: boolean;
  comment?: string;
}
