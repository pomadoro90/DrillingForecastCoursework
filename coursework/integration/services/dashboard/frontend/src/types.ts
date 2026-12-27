export type Target = 'P' | 'M';
export type RangePreset = 'control' | 'val' | 'all' | 'custom';

export interface DepthRange {
  from: number;
  to: number;
  preset: RangePreset;
}

export interface WellInfo {
  well_id: string;
  name: string;
  field: string | null;
  cluster: string | null;
  customer: string | null;
  depth_from_m: number;
  depth_to_m: number;
  measurements: number;
  predictions: number;
  models: { model_id: string; display_name: string }[];
}

export interface LiveMetric {
  model_id: string;
  display_name: string;
  target: Target;
  unit: string;
  n: number;
  mae: number | null;
  rmse: number | null;
  r2: number | null;
  delta_r2: number | null;
  bias: number | null;
  p95_abs_error: number | null;
  max_abs_error: number | null;
}

export interface ResearchMetric {
  model: string;
  target: Target;
  mae: number;
  rmse: number;
  r2: number;
  stage: string;
  source: string;
  n?: number | null;
  scenario?: string;
  split?: string;
}

export interface ModelInfo {
  model_id: string;
  display_name: string;
  task: string;
  targets: Target[];
  architecture: string;
  scenario: string;
  window: number;
  n_features: number;
  n_models: number;
  n_params: number;
  artifact: string;
  artifact_size_kb: number;
}

export interface AnomalyRow {
  depth_m: number;
  model_id: string;
  rock: string | null;
  torque_fact: number | null;
  torque_pred: number | null;
  torque_error: number | null;
  torque_abs_error: number;
  pressure_fact: number | null;
  pressure_pred: number | null;
  pressure_error: number | null;
  pressure_abs_error: number;
  status: 'deviation' | 'attention' | 'normal';
}

export interface AnomalyCounts {
  deviation: number;
  attention: number;
  normal: number;
  total: number;
  torque_deviations: number;
  pressure_deviations: number;
}

export interface Overview {
  well: WellInfo & { customer?: string | null };
  range: { from_depth_m: number; to_depth_m: number; measurements: number };
  kpis: {
    measurements_total: number;
    measurements_in_range: number;
    predictions_in_range: number;
    argillite_missing_pct: number;
    rocks: Record<string, number>;
    avg_pressure_atm: number | null;
    avg_torque_knm: number | null;
    avg_rop_mh: number | null;
    anomalies_total: number;
    anomalies_share_pct: number;
    notes_count: number;
  };
  anomaly_thresholds: { torque_knm: number; pressure_atm: number };
  anomaly_counts: AnomalyCounts;
  live_metrics: LiveMetric[];
  research_metrics: ResearchMetric[];
  models: ModelInfo[];
  anomalies_top: AnomalyRow[];
}

export interface SeriesResponse {
  well_id: string;
  target: Target;
  unit: string;
  from_depth_m: number;
  to_depth_m: number;
  depths: number[];
  actual: (number | null)[];
  rocks?: (string | null)[];
  predictions: Record<string, { display_name: string; values: (number | null)[]; avg_latency_ms: number | null }>;
  n_measurements: number;
}

export interface AnomaliesResponse {
  well_id: string;
  from_depth_m: number;
  to_depth_m: number;
  thresholds: { torque_knm: number; pressure_atm: number };
  counts: AnomalyCounts;
  total_returned: number;
  items: AnomalyRow[];
}

export interface MeasurementRow {
  depth_m: number;
  pressure_atm: number;
  torque_knm: number;
  rop_mh: number | null;
  dmk_min_m: number | null;
  mud_density_in_g_cm3: number | null;
  temp_out_c: number | null;
  methane_pct: number | null;
  ethane_pct: number | null;
  argillite_pct: number | null;
  siltstone_pct: number | null;
  sandstone_pct: number | null;
  dominant_rock: string | null;
  quality_flag: string;
  source: string | null;
}

export interface MeasurementsResponse {
  well_id: string;
  total: number;
  total_all: number;
  page: number;
  page_size: number;
  pages: number;
  rocks: string[];
  items: MeasurementRow[];
  range: { min_depth: number | null; max_depth: number | null };
}

export interface PredictResponse {
  well_id: string;
  depth_m: number;
  horizon_m: number;
  request_id: string | null;
  predictions: { model_id: string; display_name: string; target: Target; value: number; unit: string; latency_ms: number }[];
  total_latency_ms: number;
}

export interface HealthResponse {
  status: string;
  database: string;
  models_loaded: number;
  default_model_ids: string[];
  well_id: string;
  measurements_in_db: number | null;
}
