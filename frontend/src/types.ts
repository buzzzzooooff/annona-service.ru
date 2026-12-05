
export type UserRole = 'employee' | 'operator' | 'manager' | 'superadmin';

export interface User {
  id: number;
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  role: UserRole;
  is_first_login: boolean;
  requires_privacy_consent: boolean;
  employee_number?: string;
  office_timezone?: string | null;
  kitchen_name?: string | null;
}

export interface AuthResponse {
  user: User;
  detail: string;
}

export interface ApiError {
  detail?: string;
  non_field_errors?: string[];
}
