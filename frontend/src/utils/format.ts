import type { Category, DataKind } from '../types'
export const RISK_COLOR: Record<Category, string> = { Low: '#3DDC97', Moderate: '#FFB020', High: '#FF6B4A', Severe: '#FF2D78' }
export const riskColor = (c?: string) => RISK_COLOR[(c as Category)] ?? '#A6C5C0'
export const fmtTime = (iso?: string | null) => (iso ? new Date(iso).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' }) : '—')
export const fmtMm = (v?: number | null) => (v == null ? '—' : `${v.toFixed(1)} mm`)
export const KIND_LABEL: Record<DataKind, string> = {
  live: 'Live (model analysis)', forecast: 'Forecast', model: 'Model prediction', experimental: 'Experimental model',
  sample: 'Sample data', cached: 'Cached', reanalysis: 'Reanalysis', unavailable: 'Unavailable', official: 'Official warning',
}
export const KIND_COLOR: Record<DataKind, string> = {
  live: '#00E5C3', forecast: '#7CC8FF', model: '#00E5C3', experimental: '#FFB020', sample: '#FFB020',
  cached: '#A6C5C0', reanalysis: '#A6C5C0', unavailable: '#FF4D4F', official: '#3DDC97',
}
export function download(url: string) { const a = document.createElement('a'); a.href = url; a.rel = 'noopener'; a.click() }
