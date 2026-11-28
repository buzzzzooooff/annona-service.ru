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
  planned_arrival: string;
  order_ids: number[];
}

export interface ChangeDeliveryStatusData {
  status: DeliveryStatus;
  comment?: string;
}
