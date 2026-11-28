
export type UserRole = 'employee' | 'operator' | 'superadmin';

export interface User {
  id: number;
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  role: UserRole;
  is_first_login: boolean;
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
