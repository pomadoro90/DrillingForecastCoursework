import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { api } from './api';
import type { DepthRange, HealthResponse, WellInfo } from './types';
import { DEFAULT_RANGE } from './utils';

interface AppStateValue {
  wells: WellInfo[];
  well: WellInfo | null;
  wellId: string;
  setWellId: (id: string) => void;
  range: DepthRange;
  setRange: (r: DepthRange) => void;
  health: HealthResponse | null;
  refreshKey: number;
  refresh: () => void;
  loadingWells: boolean;
  globalError: string | null;
}

const AppContext = createContext<AppStateValue | null>(null);

export function AppProvider({ children }: { children: ReactNode }) {
  const [wells, setWells] = useState<WellInfo[]>([]);
  const [wellId, setWellId] = useState('78929GB');
  const [range, setRange] = useState<DepthRange>(DEFAULT_RANGE);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [loadingWells, setLoadingWells] = useState(true);
  const [globalError, setGlobalError] = useState<string | null>(null);

  const refresh = useCallback(() => setRefreshKey(k => k + 1), []);

  useEffect(() => {
    let alive = true;
    setLoadingWells(true);
    Promise.all([api.wells(), api.health().catch(() => null)])
      .then(([w, h]) => {
        if (!alive) return;
        setWells(w.wells);
        if (w.wells.length && !w.wells.some(x => x.well_id === wellId)) setWellId(w.wells[0].well_id);
        setHealth(h);
        setGlobalError(null);
      })
      .catch((e: Error) => {
        if (alive) setGlobalError(e.message || 'Сервис прогнозирования недоступен');
      })
      .finally(() => { if (alive) setLoadingWells(false); });
    return () => { alive = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [refreshKey]);

  const well = useMemo(() => wells.find(w => w.well_id === wellId) ?? null, [wells, wellId]);
  const value = useMemo<AppStateValue>(() => ({
    wells, well, wellId, setWellId, range, setRange, health, refreshKey, refresh, loadingWells, globalError,
  }), [wells, well, wellId, range, health, refreshKey, refresh, loadingWells, globalError]);

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useApp(): AppStateValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useApp must be used within AppProvider');
  return ctx;
}
