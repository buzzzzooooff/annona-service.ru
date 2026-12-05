import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { api } from './api';
import { useAuth } from './auth';
import type { OfficeOption } from './types/settings';

const OfficeContext = createContext<{
  officeId: string; setOfficeId: (id: string) => void; offices: OfficeOption[];
}>({ officeId: '', setOfficeId: () => undefined, offices: [] });

export function useOfficeScope() {
  return useContext(OfficeContext);
}

export function OfficeScopeProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const [officeId, setOfficeId] = useState('');
  const [offices, setOffices] = useState<OfficeOption[]>([]);
  useEffect(() => {
    let current = true;
    setOfficeId('');
    setOffices([]);
    if (user?.role === 'operator' || user?.role === 'superadmin') {
      api.get<OfficeOption[]>('/schedules/offices/').then(({ data }) => {
        if (current) setOffices(data);
      }).catch(() => undefined);
    }
    return () => { current = false; };
  }, [user?.id, user?.role]);
  return <OfficeContext.Provider value={{ officeId, setOfficeId, offices }}>{children}</OfficeContext.Provider>;
}
