import type {
  AnomaliesResponse, HealthResponse, MeasurementsResponse, Overview, PredictResponse,
  ResearchMetric, SeriesResponse, Target, WellInfo,
} from './types';

const BASE = '';

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    let detail = `Ошибка ${res.status}`;
    try {
      const body = await res.json();
      detail = typeof body?.detail === 'string' ? body.detail : JSON.stringify(body?.detail ?? body);
    } catch {
      /* ignore */
    }
    throw new ApiError(detail, res.status);
  }
  return res.json() as Promise<T>;
}

function qs(params: Record<string, string | number | boolean | undefined | null>): string {
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== '') sp.set(k, String(v));
  }
  const s = sp.toString();
  return s ? `?${s}` : '';
}

export const api = {
  health: () => request<HealthResponse>('/health'),
  wells: () => request<{ wells: WellInfo[] }>('/api/wells'),
  overview: (wellId: string, from: number, to: number) =>
    request<Overview>(`/api/overview${qs({ well_id: wellId, from_depth: from, to_depth: to })}`),
  series: (wellId: string, from: number, to: number, target: Target, models?: string[]) =>
    request<SeriesResponse>(`/api/series${qs({ well_id: wellId, from_depth: from, to_depth: to, target, models: models?.join(',') })}`),
  anomalies: (wellId: string, from: number, to: number, modelId?: string, torque = 0.5, pressure = 3.0, onlyAnomalies = false) =>
    request<AnomaliesResponse>(`/api/anomalies${qs({
      well_id: wellId, from_depth: from, to_depth: to, model_id: modelId,
      torque_threshold: torque, pressure_threshold: pressure, only_anomalies: onlyAnomalies,
    })}`),
  researchMetrics: (target?: Target, source = 'final_test.csv') =>
    request<{ metrics: ResearchMetric[]; count: number }>(`/api/model-metrics${qs({ target, source })}`),
  measurements: (params: {
    wellId: string; from?: number; to?: number; rock?: string; flag?: string; search?: string;
    page?: number; pageSize?: number; sort?: string; order?: 'asc' | 'desc';
  }) => request<MeasurementsResponse>(`/api/measurements${qs({
    well_id: params.wellId, from_depth: params.from, to_depth: params.to, rock: params.rock,
    flag: params.flag, search: params.search, page: params.page, page_size: params.pageSize,
    sort: params.sort, order: params.order,
  })}`),
  predict: (wellId: string, depth: number) =>
    request<PredictResponse>('/predict', {
      method: 'POST',
      body: JSON.stringify({ well_id: wellId, depth_m: depth, persist: true }),
    }),
};
