
import { api } from '../api';

export interface ReportFilters {
  date_from: string;
  date_to: string;
  organization_id?: string;
  office_id?: string;
  kitchen_id?: string;
}

function buildParams(filters: ReportFilters) {
  return Object.fromEntries(
    Object.entries(filters).filter(([, value]) => value !== ''),
  );
}

export async function getReport(filters: ReportFilters) {
  const response = await api.get('/reports/', {
    params: buildParams(filters),
  });

  return response.data;
}

export async function downloadReport(
  format: 'excel' | 'pdf',
  filters: ReportFilters,
) {
  const response = await api.get(`/reports/export/${format}/`, {
    params: buildParams(filters),
    responseType: 'blob',
  });

  const blob = new Blob([response.data], {
    type:
      format === 'excel'
        ? 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        : 'application/pdf',
  });

  const url = window.URL.createObjectURL(blob);
  const link = document.createElement('a');

  link.href = url;
  link.download =
    format === 'excel'
      ? 'corporate_food_report.xlsx'
      : 'corporate_food_report.pdf';

  document.body.appendChild(link);
  link.click();
  link.remove();

  window.URL.revokeObjectURL(url);
}
