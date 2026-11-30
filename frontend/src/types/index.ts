export type Category = 'Low' | 'Moderate' | 'High' | 'Severe'
export type DataKind = 'live' | 'forecast' | 'model' | 'experimental' | 'sample' | 'cached' | 'reanalysis' | 'unavailable' | 'official'

export interface Factor { feature: string; value: number; contribution: number }
export interface Prediction {
  id: number; location_id: number | null; lat: number; lon: number; created_at: string; horizon_hours: number
  probability: number; risk_score: number; category: Category; model_version: string; experimental: boolean
  factors: Factor[]; weather_as_of: string; rain_1h?: number; rain_3h?: number; rain_24h?: number
  uncertainty?: { calibrated: boolean; expected_calibration_error_test: number; note: string }
  provenance?: { weather_kind: string; weather_provider: string; weather_cached: boolean; static_source: string; model_kind: string; static_assignment?: string; static_distance_km?: number }
  location?: { id: number; name: string }; alerts_triggered?: number[]; disclaimer?: string; flag?: boolean
}
export interface Zone { type: 'Feature'; id: number; geometry: any; properties: { id: number; name: string; static_risk_class: string; is_sample: boolean; source: string; location_id: number | null; centroid: [number, number] | null } }
export interface Alert { id: number; area_name: string; severity: string; source_type: string; trigger_reason: string; recommended_action: string; status: string; experimental: boolean; issued_at: string; updated_at: string; data_source: string; freshness?: string; weather_as_of?: string | null; valid_until?: string | null; advisory_reference?: string | null; advisory_issuer?: string | null; advisory_source_url?: string | null }
export interface Incident { id: number; lat: number; lon: number; occurred_at: string; severity: string; description: string; status: string; is_sample: boolean; image_url: string | null; reporter_id?: number }
export interface Paged<T> { total: number; page: number; page_size: number; items: T[] }
export interface Summary {
  monitored_zones: number; active_alerts: number; forecast_next_24h_mm: number | null; last_refresh: string | null
  weather: { status: string; reason?: string; precipitation_mm?: number; temperature_c?: number; humidity_pct?: number; wind_kmh?: number; time?: string; cached?: boolean; data_kind?: string }
  risk: { status: string; category?: Category; risk_score?: number; experimental?: boolean; as_of?: string }
}
