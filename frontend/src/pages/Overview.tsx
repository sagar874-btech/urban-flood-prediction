import { Link } from 'react-router-dom'
import { ArrowRight, CloudRain, Droplets, Map as MapIcon, Radar, ShieldCheck } from 'lucide-react'
import { useApi } from '../hooks/useApi'
import FloodMap from '../maps/FloodMap'
import { DataBadge, Label, Notice, RiskBadge, Stat } from '../components/ui'
import type { Paged, Prediction, Summary, Zone } from '../types'
import { fmtMm, fmtTime } from '../utils/format'
import { latestByLocation } from '../utils/predictions'

export default function Overview() {
  const sum = useApi<Summary>('/dashboard/summary', { pollMs: 300000 })
  const zones = useApi<{ features: Zone[] }>('/flood-zones')
  const preds = useApi<Paged<Prediction>>('/predictions/latest')
  const s = sum.data
  const wxOk = s?.weather.status === 'ok'
  const risk = s?.risk
  return (
    <div className="space-y-16">
      <section className="grid items-center gap-10 lg:grid-cols-[1.05fr_1fr]">
        <div>
          <Label className="text-accent">GIS · Machine learning · Bengaluru</Label>
          <h1 className="h-display mt-5 text-[clamp(3.4rem,9vw,8rem)]">Explore<br /><span className="text-accent">Flood data.</span></h1>
          <p className="mt-6 max-w-xl text-lg text-muted">Research prototype: actual Bengaluru GIS layers, weather and retrospective flood-report analysis. No validated short-term flood forecast is available. Synthetic predictions require explicit demo mode.</p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link to="/map" className="btn-primary">EXPLORE LIVE MAP <ArrowRight className="h-4 w-4" /></Link>
            <Link to="/predictions" className="btn-ghost">VIEW PREDICTIONS</Link>
          </div>
          <div className="mt-8 flex items-center gap-3"><Label>City</Label><select className="input !w-auto" aria-label="City" defaultValue="Bengaluru"><option>Bengaluru</option></select><Label className="normal-case tracking-normal">More cities: add zones via the geodata import.</Label></div>
        </div>
        <div className="relative">
          <FloodMap zones={zones.data?.features ?? []} preds={latestByLocation(preds.data?.items ?? [])} layers={{ zones: true, risk: true, rain: true, incidents: false }} height={480} zoom={10} />
          <div className="absolute right-3 top-3 z-[1000] flex flex-col items-end gap-2">
            <DataBadge kind={wxOk ? 'live' : 'unavailable'} label={wxOk ? 'Live data connected' : 'Weather offline'} />
          </div>
          <div className="absolute left-3 top-3 z-[1000] w-56 rounded-xl border border-line bg-bg/90 p-4 backdrop-blur">
            <Label>Nearest monitoring location · model status</Label>
            <div className="mt-2">{risk?.status === 'ok' ? <RiskBadge category={risk.category} score={risk.risk_score} /> : <span className="text-sm text-muted">No prediction yet</span>}</div>
            {risk?.experimental && <div className="mt-2"><DataBadge kind="experimental" label="Synthetic-trained" /></div>}
            <hr className="my-3 border-line" />
            <Label>Weather</Label>
            <div className="mt-1 text-sm">{wxOk ? <>{s?.weather.temperature_c}°C · {s?.weather.humidity_pct}% RH<br />{fmtMm(s?.weather.precipitation_mm)} now</> : 'Unavailable'}</div>
          </div>
        </div>
      </section>

      {sum.error && <Notice tone="error">Could not load the dashboard summary: {sum.error.message}</Notice>}
      {s && !wxOk && <Notice>Weather provider unavailable{s.weather.reason ? `: ${s.weather.reason}` : ''}. Rainfall figures are not shown instead of being guessed.</Notice>}

      <section className="panel grid overflow-hidden md:grid-cols-5" aria-label="Key statistics">
        <Stat label="Rainfall now" value={wxOk ? fmtMm(s?.weather.precipitation_mm) : '—'} badge={<DataBadge kind={wxOk ? 'live' : 'unavailable'} label={wxOk ? 'Model analysis' : undefined} />} />
        <Stat label="Forecast 24 h" value={fmtMm(s?.forecast_next_24h_mm)} badge={<DataBadge kind={s?.forecast_next_24h_mm != null ? 'forecast' : 'unavailable'} />} />
        <Stat label="Flood risk" value={risk?.status === 'ok' ? risk.category : '—'} badge={risk?.status === 'ok' ? <DataBadge kind={risk.experimental ? 'experimental' : 'model'} /> : <DataBadge kind="unavailable" label="No run yet" />} sub={risk?.as_of ? fmtTime(risk.as_of) : undefined} />
        <Stat label="Monitored zones" value={s?.monitored_zones ?? '—'} badge={<DataBadge kind="sample" label="Sample zones" />} />
        <Stat label="Active alerts" value={s?.active_alerts ?? '—'} sub={<Link className="text-accent hover:underline" to="/alerts">view</Link>} />
      </section>

      <section>
        <Label className="text-accent">How it works</Label>
        <h2 className="h-display mt-3 text-5xl">Three steps to the finale.</h2>
        <div className="mt-8 grid gap-4 md:grid-cols-3">
          {[[CloudRain, '01', 'Ingest', 'Hourly rainfall, humidity and temperature are pulled from Open-Meteo and cached with timestamps.'],
            [Radar, '02', 'Predict', 'Terrain, drainage, land-use and rolling rainfall features feed a calibrated gradient-boosting model.'],
            [ShieldCheck, '03', 'Alert', 'Threshold and model rules raise de-duplicated alerts, each labelled by its source type.']].map(([Icon, n, t, d]: any) => (
            <article key={n} className="panel p-6"><div className="flex items-center justify-between"><span className="grid h-9 w-9 place-items-center rounded-lg border border-accent/60 font-mono text-sm text-accent">{n}</span><Icon className="h-5 w-5 text-muted" /></div><h3 className="mt-5 text-2xl font-semibold">{t}</h3><p className="mt-2 text-muted">{d}</p></article>))}
        </div>
      </section>

      <section className="panel overflow-hidden">
        <div className="panel-hd"><Label>Data honesty</Label><DataBadge kind="sample" label="Read before use" /></div>
        {[['LIVE', 'Weather values are Open-Meteo model analysis / forecast, not rain-gauge readings.'],
          ['MODEL', 'Predictions are calibrated probabilities for the next 3 hours; they are not flood depth or arrival time.'],
          ['SAMPLE', 'Zone polygons, terrain attributes, incidents and historical events shipped with the project are illustrative.'],
          ['OFFICIAL', 'No official warning feed is integrated. Follow IMD / KSNDMC / BBMP advisories.']].map(([k, v]) => <div key={k} className="row"><Label>{k}</Label><p>{v}</p></div>)}
      </section>

      <section className="border-t border-line py-16 text-center">
        <Label className="text-accent">Bengaluru ■ Urban flood intelligence</Label>
        <h2 className="h-display mx-auto mt-4 !normal-case text-[clamp(3rem,8vw,7rem)] !leading-[0.95]">Are you ready?</h2>
        <p className="mt-4 text-muted">Open the live map and check your area before the next downpour.</p>
        <Link to="/map" className="btn-primary mt-8"><MapIcon className="h-4 w-4" /> Open live map</Link>
        <div className="mt-6 flex justify-center gap-2 text-xs text-muted"><Droplets className="h-4 w-4 text-accent" /> Not an official warning system.</div>
      </section>
    </div>
  )
}
