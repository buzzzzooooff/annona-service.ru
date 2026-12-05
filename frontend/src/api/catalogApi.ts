
import { api } from '../api';

export async function getCategories() {
  const response = await api.get('/catalog/categories/');
  return response.data;
}

export async function createCategory(data: { name: string }) {
  return api.post('/catalog/categories/create/', data);
}

export async function updateCategory(
  id: number,
  data: Partial<{ name: string; is_active: boolean }>,
) {
  return api.patch(`/catalog/categories/${id}/`, data);
}

export async function getProducts() {
  const response = await api.get('/catalog/products/');
  return response.data;
}

export async function createProduct(data: FormData) {
  return api.post('/catalog/products/create/', data, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
}

export async function updateProduct(id: number, data: FormData) {
  return api.patch(`/catalog/products/${id}/`, data, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
}

export async function updateProductStatus(id: number, is_active: boolean) {
  return api.patch(`/catalog/products/${id}/`, { is_active });
}

export async function getOrganizations() {
  const response = await api.get('/organizations/');
  return response.data;
}

export async function getOrganizationProducts(organizationId?: number) {
  const query = organizationId
    ? `?organization=${organizationId}`
    : '';

  const response = await api.get(
    `/catalog/organization-products/${query}`,
  );
  return response.data;
}

export async function createOrganizationProduct(data: {
  organization: number;
  product: number;
  price: string;
  is_available: boolean;
}) {
  return api.post('/catalog/organization-products/create/', data);
}

export async function updateOrganizationProduct(
  id: number,
  data: Partial<{ price: string; is_available: boolean }>,
) {
  return api.patch(`/catalog/organization-products/${id}/`, data);
}

export async function getOfficePrices(office: number) {
  return (await api.get('/catalog/office-prices/', { params: { office } })).data;
}

export async function createOfficePrice(data: { office: number; product: number; price: string; is_available: boolean }) {
  return api.post('/catalog/office-prices/', data);
}

export async function updateOfficePrice(id: number, data: { price: string; is_available: boolean }) {
  return api.patch(`/catalog/office-prices/${id}/`, data);
}
