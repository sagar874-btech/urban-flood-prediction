import { FormEvent, useState } from 'react'
import { Link } from 'react-router-dom'
import { LocateFixed, Search } from 'lucide-react'
import { api, ApiError } from '../api/client'
import { useApi } from '../hooks/useApi'
import FloodMap, { Layers } from '../maps/FloodMap'
import { DataBadge, Label, Notice, Panel, RiskBadge, Spinner, humanize } from '../components/ui'
import type { Alert, Incident, Paged, Prediction, Zone } from '../types'
import { fmtMm, fmtTime, riskColor } from '../utils/format'
import { GUIDANCE, latestByLocation } from '../utils/predictions'

export default function LiveMap() {
  const zones = useApi<{ features: Zone[] }>('/flood-zones')
  const preds = useApi<Paged<Prediction>>('/predictions/latest', { pollMs: 120000 })
  const inc = useApi<Paged<Incident>>('/incidents?page_size=300')
  const alerts = useApi<Paged<Alert>>('/alerts?status=active&page_size=50', { pollMs: 60000 })
  const [layers, setLayers] = useState<Layers>({ zones: true, risk: true, rain: true, incidents: true, drains: false, wards: false, hotspots: false, history: false, elevation: false, slope: false, landcover: false })
  const [sel, setSel] = useState<Zone | null>(null)
  const [pt, setPt] = useState<{ lat: number; lon: number; name?: string } | null>(null)
  const [q, setQ] = useState(''); const [hits, setHits] = useState<any[]>([]); const [sErr, setSErr] = useState('')
  const [result, setResult] = useState<Prediction | null>(null); const [busy, setBusy] = useState(false); const [pErr, setPErr] = useState('')

  const target = sel?.properties.centroid ? { lat: sel.properties.centroid[0], lon: sel.properties.centroid[1], name: sel.properties.name } : pt
  const wx = useApi<any>(target ? `/weather/current?lat=${target.lat}&lon=${target.lon}` : null)
  const latest = sel?.properties.location_id != null ? latestByLocation(preds.data?.items ?? [])[sel.properties.location_id] : undefined
  const shown = result && Date.now() - Date.parse(result.weather_as_of) >= 0 && Date.now() - Date.parse(result.weather_as_of) <= 10800000 ? result : latest
  const areaAlerts = (alerts.data?.items ?? []).filter(a => !sel || a.area_name === sel.properties.name)

  async function search(e: FormEvent) {
    e.preventDefault(); setSErr('')
    try { const r = await api.get<any>(`/locations/search?q=${encodeURIComponent(q)}`); setHits(r.results); if (!r.results.length) setSErr('No match. Try a zone name or "lat, lon".') }
    catch (err) { setSErr((err as ApiError).message) }
  }
  const choose = (h: any) => { setHits([]); setResult(null); setPErr(''); const z = zones.data?.features.find(f => f.properties.location_id === h.id); z ? (setSel(z), setPt(null)) : (setSel(null), setPt({ lat: h.lat, lon: h.lon, name: h.name })) }
  async function run() {
    if (!target) return; setBusy(true); setPErr(''); setResult(null)
    try { setResult(await api.post<Prediction>('/predictions', { lat: target.lat, lon: target.lon })); preds.refetch(); alerts.refetch() }
    catch (e) { setPErr((e as ApiError).message) } finally { setBusy(false) }
  }
  function locate() {
    if (!navigator.geolocation) return setSErr('Geolocation is not supported by this browser.')
    setSErr('')
    navigator.geolocation.getCurrentPosition(
      p => { setSel(null); setPt({ lat: p.coords.latitude, lon: p.coords.longitude, name: 'My location' }); setResult(null); setPErr('') },
      () => setSErr('Could not get your location. Allow location access, or search for your area instead.'), { timeout: 10000 })
  }
  const toggle = (k: keyof Layers) => setLayers(l => ({ ...l, ...(k === "elevation" ? { slope: false, landcover: false } : k === "slope" ? { elevation: false, landcover: false } : k === "landcover" ? { elevation: false, slope: false } : {}), [k]: !l[k] }))

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)]">
      <div className="space-y-4">
        <form onSubmit={search} className="relative flex gap-2" role="search">
          <input className="input" value={q} onChange={e => setQ(e.target.value)} placeholder='Search zone, postal code or "12.93, 77.68"' aria-label="Search location" minLength={2} required />
          <button className="btn-primary !px-4" aria-label="Search"><Search className="h-4 w-4" /></button>
          <button type="button" className="btn-ghost !px-4" onClick={locate} aria-label="Use my location"><LocateFixed className="h-4 w-4" /><span className="hidden sm:inline">My location</span></button>
          {hits.length > 0 && <ul className="absolute left-0 right-0 top-full z-[1200] mt-1 overflow-hidden rounded-lg border border-line bg-bg2">{hits.map((h, i) => <li key={i}><button type="button" onClick={() => choose(h)} className="flex w-full justify-between px-4 py-2 text-left hover:bg-card"><span>{h.name}</span><Label>{h.type.replace('_', ' ')}</Label></button></li>)}</ul>}
        </form>
        {sErr && <Notice tone="info">{sErr}</Notice>}
        <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Map layers">
          {([['zones', 'Zones'], ['risk', 'Validated risk only'], ['rain', 'Rainfall'], ['incidents', 'Incidents'], ['drains', 'Stormwater drains'], ['wards', 'GBA wards'], ['hotspots', 'Mapped flood locations'], ['history', 'Historical flood reports'], ['elevation', 'Ward elevation'], ['slope', 'Ward slope'], ['landcover', 'Built-up land']] as const).map(([k, l]) => (
            <button key={k} onClick={() => toggle(k)} aria-pressed={layers[k]} className={`pill transition ${layers[k] ? 'border-accent bg-accent/10 text-accent' : 'text-muted'}`}>{l}</button>))}
          <span className="ml-auto"><DataBadge kind="sample" label="Zones: sample" /></span>
        </div>
        <FloodMap zones={zones.data?.features ?? []} preds={latestByLocation(preds.data?.items ?? [])} incidents={inc.data?.items ?? []} layers={layers}
          selectedId={sel?.id} onSelect={z => { setSel(z); setPt(null); setResult(null); setPErr('') }} onMapClick={(lat, lon) => { setSel(null); setPt({ lat, lon }); setResult(null); setPErr('') }} picked={pt} height="min(72vh, 680px)" />
        {zones.error && <Notice tone="error">Zones failed to load: {zones.error.message}</Notice>}
      </div>

      <aside className="space-y-4" aria-live="polite">
        <Panel title="Selected location" right={target && <DataBadge kind={sel ? 'sample' : 'live'} label={sel ? 'Sample zone' : 'Map point'} />}>
          <div className="p-5">
            {!target ? <p className="text-muted">Select a zone on the map, search above, or click anywhere to inspect that point.</p> : <>
              <h2 className="font-display text-3xl font-bold">{target.name ?? `${target.lat.toFixed(4)}, ${target.lon.toFixed(4)}`}</h2>
              <p className="mt-1 font-mono text-xs text-muted">{target.lat.toFixed(4)}°N {target.lon.toFixed(4)}°E</p>
              <button className="btn-primary mt-4 w-full" onClick={run} disabled={busy}>{busy ? <Spinner /> : null} RUN RESEARCH DEMO</button>
              {pErr && <div className="mt-3"><Notice tone="error">{pErr}</Notice></div>}
            </>}
          </div>
        </Panel>

        {target && <Panel title="Current weather" right={wx.data && <DataBadge kind={wx.data.cached ? 'cached' : 'live'} label="Model analysis" />}>
          {wx.loading ? <div className="p-5"><Spinner /></div> : wx.error ? <div className="p-5"><Notice>Weather unavailable: {wx.error.message}</Notice></div> : <>
            <div className="row"><Label>Rain now</Label><span>{fmtMm(wx.data?.precipitation_mm)}</span></div>
            <div className="row"><Label>Temp</Label><span>{wx.data?.temperature_c}°C</span></div>
            <div className="row"><Label>Humidity</Label><span>{wx.data?.humidity_pct}%</span></div>
            <div className="row"><Label>Wind</Label><span>{wx.data?.wind_kmh} km/h</span></div>
            <div className="row"><Label>Updated</Label><span>{fmtTime(wx.data?.time)}</span></div></>}
        </Panel>}

        {(sel || result) && <Panel title="Experimental three-hour model" right={shown && <DataBadge kind={shown.experimental ? 'experimental' : 'model'} />}>
          {!shown ? <p className="p-5 text-muted">No prediction stored for this zone yet. Run one above.</p> : <div className="space-y-4 p-5">
            <div className="flex items-end justify-between"><div className="font-display text-6xl font-bold" style={{ color: riskColor(shown.category) }}>{shown.risk_score.toFixed(0)}<span className="text-xl text-muted">/100</span></div><RiskBadge category={shown.category} /></div>
            {shown.uncertainty && <p className="text-sm text-muted">Calibrated probability {(shown.probability * 100).toFixed(1)}% · test calibration error {(shown.uncertainty.expected_calibration_error_test * 100).toFixed(1)} pts. {shown.uncertainty.note}</p>}
            {shown.experimental && <Notice>{shown.disclaimer ?? "Experimental model: not an operationally validated flood forecast."}</Notice>}
            <div><Label>Contributing factors</Label><ul className="mt-2 space-y-2">{shown.factors.slice(0, 5).map(f => (
              <li key={f.feature} className="text-sm"><div className="flex justify-between"><span>{humanize(f.feature)}</span><span className="font-mono text-xs text-muted">{f.contribution >= 0 ? '+' : ''}{(f.contribution * 100).toFixed(1)} pts</span></div>
                <div className="mt-1 h-1.5 rounded bg-bg2"><div className="h-full rounded" style={{ width: `${Math.min(100, Math.abs(f.contribution) * 200)}%`, background: f.contribution >= 0 ? '#FF6B4A' : '#3DDC97' }} /></div></li>))}</ul></div>
            {shown.provenance && <p className="text-xs text-muted">Terrain source: {shown.provenance.static_source}. {shown.provenance.static_assignment === "nearest_zone_approximation" ? `Nearest-zone estimate (${shown.provenance.static_distance_km ?? "unknown"} km from centre).` : ""} Weather: {shown.provenance.weather_provider} model analysis{shown.provenance.weather_cached ? " (cached)" : ""}.</p>}
            <p className="font-mono text-[11px] uppercase text-muted">Weather as of {fmtTime(shown.weather_as_of)} · model {shown.model_version}</p>
          </div>}
        </Panel>}

        {shown && <Panel title="Precautions"><p className="p-5">{GUIDANCE[shown.category]}<span className="mt-2 block text-xs text-muted">General guidance only — not an official instruction.</span></p></Panel>}

        <Panel title={`Active alerts${sel ? ` · ${sel.properties.name}` : ''}`} right={<Link className="text-sm text-accent hover:underline" to="/alerts">All</Link>}>
          {areaAlerts.length === 0 ? <p className="p-5 text-muted">No active alerts reported. This is not an all-clear.</p> : areaAlerts.slice(0, 4).map(a => <div key={a.id} className="row"><RiskBadge category={a.severity} /><div><p className="text-sm">{a.trigger_reason}</p><Label>{a.data_source} · {fmtTime(a.issued_at)}</Label></div></div>)}
        </Panel>
      </aside>
    </div>
  )
}
