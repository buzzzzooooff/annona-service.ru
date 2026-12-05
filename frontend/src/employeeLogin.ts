const employeeCardKey = 'annona.employee-card';

export function rememberedEmployeeCard() {
  try {
    return localStorage.getItem(employeeCardKey) ?? '';
  } catch {
    return '';
  }
}

export function rememberEmployeeCard(card: string) {
  try {
    if (card) localStorage.setItem(employeeCardKey, card);
    else localStorage.removeItem(employeeCardKey);
  } catch {
    // The full sign-in form still works when browser storage is unavailable.
  }
}
