// 与后端 latest.json / history.json 的契约一一对应

export type SignalLight = "green" | "yellow" | "red";
export type CompositeBand = "bullish" | "neutral" | "risk";
export type RegimeState = "bull" | "bear";

export interface Dimension {
  key: string;
  label: string;
  score: number;
  weight: number;
  n: number;
}

export interface Indicator {
  key: string;
  label: string;
  dim: string;
  dim_label: string;
  value: number;
  threshold: number | null;
  triggered: boolean;
  percentile: number;
  source: string;
}

export interface BacktestRow {
  event: string;
  actual_top: string;
  detected_peak: string | null;
  lag_days: number | null;
  hit: boolean;
}

export interface Latest {
  as_of: string;
  spx: number;
  composite_score: number;
  composite_band: CompositeBand;
  signal_pct: number;
  signal_light: SignalLight;
  triggered: number;
  total_indicators: number;
  regime: { state: RegimeState; since: string; p_bear: number };
  turning_point_proximity: number;
  dimensions: Dimension[];
  indicators: Indicator[];
  backtest: BacktestRow[];
  disclaimer: string;
}

export interface HistoryPoint {
  date: string;
  spx: number;
  composite: number | null;
  regime: RegimeState;
}

export interface TurningPoint {
  date: string;
  type: "peak" | "trough";
  price: number;
}

export interface History {
  series: HistoryPoint[];
  turning_points: TurningPoint[];
  bear_shading: { from: string; to: string }[];
}
