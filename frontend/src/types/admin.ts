
export interface Organization {
  id: number;
  name: string;
  legal_name: string;
  inn: string;
  is_active: boolean;
}

export interface Office {
  id: number;
  organization: number;
  organization_name?: string;
  name: string;
  city: string;
  address: string;
  timezone: string;
  kitchen: number | null;
  kitchen_name?: string | null;
  is_active: boolean;
}

export interface Kitchen {
  id: number;
  name: string;
  city: string;
  address: string;
  is_active: boolean;
  organizations: number[];
  offices: number[];
}

export interface Employee {
  id: number;
  user: number;
  username: string;
  first_name: string;
  last_name: string;
  email: string;
  organization: number;
  office: number;
  employee_number: string;
  phone: string;
}

export interface KitchenOperator {
  id: number;
  user: number;
  username: string;
  first_name: string;
  last_name: string;
  role: 'operator' | 'manager';
  email: string;
  kitchen: number;
  kitchen_name?: string;
  phone: string;
}

export type AdminSection =
  | 'organizations'
  | 'offices'
  | 'kitchens'
  | 'employees'
  | 'operators';
