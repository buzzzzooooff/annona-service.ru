export interface MenuItem {
  id: number;
  organization_product: number;
  product_name: string;
  category_name: string;
  photo: string | null;
  ingredients: string;
  allergens: string;
  price: string;
  stock_quantity: number | null;
  is_available: boolean;
}

export interface Menu {
  id: number;
  organization: number;
  date: string;
  title: string;
  is_published: boolean;
  created_at: string;
  items: MenuItem[];
}

export interface CreateOrderData {
  menu_id: number;
  items: {
    menu_item_id: number;
    quantity: number;
  }[];
  comment?: string;
}