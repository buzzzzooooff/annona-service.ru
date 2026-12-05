
export interface ProductCategory {
  id: number;
  name: string;
  is_active: boolean;
}

export interface Product {
  id: number;
  name: string;
  description: string;
  category: number;
  category_name: string;
  weight_grams: number;
  energy_kcal: number | null;
  is_halal: boolean;
  ingredients: string;
  allergens: string;
  photo: string | null;
  is_active: boolean;
  created_at: string;
}

export interface Organization {
  id: number;
  name: string;
  is_active: boolean;
}

export interface OrganizationProduct {
  id: number;
  organization: number;
  organization_name: string;
  product: number;
  product_name: string;
  price: string;
  is_available: boolean;
}

export interface OfficePrice {
  id: number;
  office: number;
  office_name: string;
  product: number;
  product_name: string;
  price: string;
  is_available: boolean;
}
