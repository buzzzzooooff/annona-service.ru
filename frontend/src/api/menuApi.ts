import { api } from '../api';
import type { Menu } from '../types/menu';

export async function getMenus(): Promise<Menu[]> {
  const response = await api.get<Menu[]>('/menus/');
  return response.data;
}