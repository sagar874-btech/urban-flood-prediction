import { ReactNode } from 'react'
import { AlertTriangle, Loader2 } from 'lucide-react'
import type { DataKind } from '../types'
import { KIND_COLOR, KIND_LABEL, riskColor } from '../utils/format'

export const Label = ({ children, className = '' }: { children: ReactNode; className?: string }) => <span className={`label ${className}`}>{children}</span>

export function Panel({ title, right, children, className = '' }: { title?: string; right?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`panel ${className}`}>
      {title && <header className="panel-hd"><Label>{title}</Label>{right}</header>}
      {children}
    </section>
  )
}

/** Every number on screen is tagged with what it actually is (live / forecast / model / sample ...). */
export function DataBadge({ kind, label }: { kind: DataKind; label?: string }) {
  const c = KIND_COLOR[kind]
  return (
    <span className="pill" style={{ color: c, borderColor: `${c}55` }} title={KIND_LABEL[kind]}>
      <span className={`h-1.5 w-1.5 rounded-full ${kind === 'live' ? 'live-dot' : ''}`} style={{ background: c }} />
      {label ?? KIND_LABEL[kind]}
    </span>
  )
}

export function RiskBadge({ category, score }: { category?: string; score?: number }) {
  const c = riskColor(category)
  return <span className="pill" style={{ color: c, borderColor: `${c}66`, background: `${c}14` }}>{category ?? 'N/A'}{score != null && ` · ${score.toFixed(0)}`}</span>
}

export function Stat({ label, value, sub, badge }: { label: string; value: ReactNode; sub?: ReactNode; badge?: ReactNode }) {
  return (
    <div className="flex flex-col gap-2 border-line p-5 md:border-r last:md:border-r-0">
      <Label>{label}</Label>
      <div className="font-display text-4xl font-bold leading-none">{value}</div>
      <div className="flex flex-wrap items-center gap-2 text-sm text-muted">{badge}{sub}</div>
    </div>
  )
}

export const Spinner = () => <Loader2 className="h-4 w-4 animate-spin text-accent" aria-label="Loading" />

export function Notice({ tone = 'warn', children }: { tone?: 'warn' | 'error' | 'info'; children: ReactNode }) {
  const c = tone === 'error' ? '#FF4D4F' : tone === 'info' ? '#7CC8FF' : '#FFB020'
  return (
    <div role="status" className="flex items-start gap-3 rounded-xl border px-4 py-3 text-sm" style={{ borderColor: `${c}55`, background: `${c}10`, color: '#E7FFF9' }}>
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" style={{ color: c }} /><div>{children}</div>
    </div>
  )
}

export const PageHead = ({ eyebrow, title, children }: { eyebrow: string; title: ReactNode; children?: ReactNode }) => (
  <div className="mb-8 grid gap-4 md:grid-cols-[1fr_minmax(0,28rem)] md:items-end">
    <div><Label className="text-accent">{eyebrow}</Label><h1 className="h-display mt-3 text-5xl md:text-6xl">{title}</h1></div>
    <p className="text-muted">{children}</p>
  </div>
)

export const humanize = (f: string) => ({
  precip_mm: 'Rain this hour', rain_1h: 'Rain 1 h', rain_3h: 'Rain 3 h', rain_6h: 'Rain 6 h', rain_12h: 'Rain 12 h', rain_24h: 'Rain 24 h',
  rain_intensity_max_3h: 'Peak intensity 3 h', rain_delta_3h: 'Rain trend 3 h', humidity: 'Humidity', temp_c: 'Temperature',
  hour_sin: 'Time of day', hour_cos: 'Time of day', is_monsoon: 'Monsoon season', elevation_m: 'Elevation', slope_deg: 'Slope',
  drain_dist_km: 'Distance to drain', impervious_pct: 'Impervious surface', hist_flood_freq: 'Past flood frequency',
} as Record<string, string>)[f] ?? f
