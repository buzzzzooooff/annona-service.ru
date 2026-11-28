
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
  is_active: boolean;
}

export interface Kitchen {
  id: number;
  name: string;
  city: string;
  address: string;
  is_active: boolean;
  organizations: number[];
}

export interface Employee {
  id: number;
  user: number;
  username: string;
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
  email: string;
  kitchen: number;
  kitchen_name?: string;
  access_level: 'senior' | 'regular';
  phone: string;
}

export type AdminSection =
  | 'organizations'
  | 'offices'
  | 'kitchens'
  | 'employees'
  | 'operators';
