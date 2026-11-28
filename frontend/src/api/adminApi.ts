
import { api } from '../api';

export async function getOrganizations() {
  return api.get('/organizations/').then((response) => response.data);
}

export async function getOffices() {
  return api.get('/organizations/offices/').then((response) => response.data);
}

export async function getKitchens() {
  return api.get('/organizations/kitchens/').then((response) => response.data);
}

export async function getEmployees() {
  return api.get('/employees/').then((response) => response.data);
}

export async function getOperators() {
  return api.get('/employees/operators/').then((response) => response.data);
}

export async function createOrganization(data: Record<string, unknown>) {
  return api.post('/organizations/', data);
}

export async function updateOrganization(id: number, data: Record<string, unknown>) {
  return api.patch(`/organizations/${id}/`, data);
}

export async function createOffice(data: Record<string, unknown>) {
  return api.post('/organizations/offices/', data);
}

export async function updateOffice(id: number, data: Record<string, unknown>) {
  return api.patch(`/organizations/offices/${id}/`, data);
}

export async function createKitchen(data: Record<string, unknown>) {
  return api.post('/organizations/kitchens/', data);
}

export async function updateKitchen(id: number, data: Record<string, unknown>) {
  return api.patch(`/organizations/kitchens/${id}/`, data);
}

export async function createEmployee(data: Record<string, unknown>) {
  return api.post('/employees/create/', data);
}

export async function updateEmployee(id: number, data: Record<string, unknown>) {
  return api.patch(`/employees/${id}/`, data);
}

export async function createOperator(data: Record<string, unknown>) {
  return api.post('/employees/operators/create/', data);
}

export async function updateOperator(id: number, data: Record<string, unknown>) {
  return api.patch(`/employees/operators/${id}/`, data);
}
