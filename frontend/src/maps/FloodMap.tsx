import { useEffect, useState } from 'react'
import { CircleMarker, GeoJSON, MapContainer, Popup, TileLayer, useMap, useMapEvents } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'
import type { Incident, Prediction, Zone } from '../types'
import { riskColor } from '../utils/format'

const TILE = (import.meta as any).env?.VITE_TILE_URL ?? 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'
const ATTR = (import.meta as any).env?.VITE_TILE_ATTRIBUTION ?? '&copy; OpenStreetMap contributors'
const NEUTRAL = '#8B9DAA'
function fresh(p?: Prediction) {
  if (!p) return false
  const age = Date.now() - Date.parse(p.weather_as_of)
  return Number.isFinite(age) && age >= 0 && age <= 3 * 3600000
}

export interface Layers { zones: boolean; risk: boolean; rain: boolean; incidents: boolean; drains?: boolean; wards?: boolean; hotspots?: boolean; history?: boolean; elevation?: boolean; slope?: boolean; landcover?: boolean }
interface Props {
  zones: Zone[]; preds?: Record<number, Prediction>; incidents?: Incident[]; layers: Layers
  selectedId?: number | null; onSelect?: (z: Zone) => void; onMapClick?: (lat: number, lon: number) => void
  picked?: { lat: number; lon: number } | null; height?: number | string; center?: [number, number]; zoom?: number
}

function useReferenceLayer(enabled: boolean | undefined, filename: string) {
  const [data, setData] = useState<any>(null)
  const [error, setError] = useState(false)
  useEffect(() => {
    if (!enabled || data) return
    const controller = new AbortController()
    setError(false)
    fetch(`${(import.meta as any).env?.BASE_URL ?? "/"}gis/${filename}`, { signal: controller.signal })
      .then(r => { if (!r.ok) throw new Error('Layer unavailable'); return r.json() })
      .then(d => { if (d?.type !== 'FeatureCollection' || !Array.isArray(d.features)) throw new Error('Invalid layer'); setData(d) })
      .catch(e => { if (e.name !== 'AbortError') setError(true) })
    return () => controller.abort()
  }, [enabled, data, filename])
  return { data, error }
}
const HOTSPOT_COLORS: Record<string, string> = { flood_prone: '#F87171', low_lying: '#60A5FA', flood_vulnerable: '#FBBF24' }

function Fly({ to }: { to?: [number, number] | null }) { const m = useMap(); useEffect(() => { if (to) m.flyTo(to, Math.max(m.getZoom(), 12), { duration: 0.6 }) }, [to?.[0], to?.[1]]); return null }
function Clicks({ cb }: { cb?: (a: number, b: number) => void }) { useMapEvents({ click: e => cb?.(e.latlng.lat, e.latlng.lng) }); return null }

export default function FloodMap({ zones, preds = {}, incidents = [], layers, selectedId, onSelect, onMapClick, picked, height = 560, center = [12.9716, 77.6246], zoom = 11 }: Props) {
  const wards = useReferenceLayer(layers.wards, 'gba_wards.geojson')
  const hotspots = useReferenceLayer(layers.hotspots, 'flood_hotspots.geojson')
  const history = useReferenceLayer(layers.history, 'groundsource_ward_reports.geojson')
  const landcover = useReferenceLayer(layers.landcover, 'ward_landcover.geojson')
  const terrain = useReferenceLayer(layers.elevation || layers.slope, 'ward_terrain.geojson')
  const [opacity,setOpacity] = useState(0.55)
  const [drains, setDrains] = useState<any>(null)
  const [drainError, setDrainError] = useState(false)
  useEffect(() => {
    if (!layers.drains || drains) return
    const controller = new AbortController()
    setDrainError(false)
    fetch(`${(import.meta as any).env?.BASE_URL ?? "/"}gis/stormwater_drains.geojson`, { signal: controller.signal })
      .then(r => { if (!r.ok) throw new Error('Drainage data unavailable'); return r.json() })
      .then(data => { if (data?.type !== 'FeatureCollection' || !Array.isArray(data.features)) throw new Error('Invalid drainage data'); setDrains(data) })
      .catch(e => { if (e.name !== 'AbortError') setDrainError(true) })
    return () => controller.abort()
  }, [layers.drains, drains])
  const sel = zones.find(z => z.id === selectedId)?.properties.centroid ?? (picked ? [picked.lat, picked.lon] as [number, number] : null)
  const colorFor = (z: Zone) => {
    const p = z.properties.location_id != null ? preds[z.properties.location_id] : undefined
    if (layers.risk && p && fresh(p) && !p.experimental) return riskColor(p.category)
    return NEUTRAL // never infer risk from missing or sample data
  }
  const stamp = zones.map(z => `${z.id}:${preds[z.properties.location_id ?? -1]?.id ?? 0}`).join('|') + `${layers.risk}${selectedId}`
  return (
    <div className="dark-tiles relative overflow-hidden rounded-2xl border border-line" style={{ height }}>
      <MapContainer center={center} zoom={zoom} style={{ height: '100%', width: '100%' }} scrollWheelZoom>
        <TileLayer url={TILE} attribution={ATTR} maxZoom={19} />
        <Fly to={sel} /><Clicks cb={onMapClick} />
        {(layers.elevation || layers.slope) && terrain.data && <GeoJSON key={layers.slope ? 'slope' : 'elevation'} data={terrain.data} style={f => {
          const n = Number(f?.properties?.[layers.slope ? 'slope_deg_mean' : 'elevation_m_mean'])
          const c = layers.slope ? (n < 2 ? '#B8E186' : n < 4 ? '#65BCA8' : '#256C99') : (n < 850 ? '#A6D96A' : n < 900 ? '#D8B365' : '#8C510A')
          return {color: '#D1D5DB', weight: 0.6, fillColor: c, fillOpacity: opacity, interactive: false}
        }} />}
        {layers.landcover && landcover.data && <GeoJSON data={landcover.data} style={f => {
          const n = Number(f?.properties?.built_up_pct)
          return {color: '#D1D5DB', weight: 0.6, fillColor: n < 30 ? '#FEE8C8' : n < 60 ? '#FDBB84' : '#B30000', fillOpacity: opacity, interactive: false}
        }} />}
        {layers.zones && <GeoJSON key={stamp} data={{ type: 'FeatureCollection', features: zones } as any}
          style={f => { const z = f as unknown as Zone; const c = colorFor(z); const s = z.id === selectedId; return { color: s ? '#E7FFF9' : c, weight: s ? 3 : 1.5, fillColor: c, fillOpacity: layers.risk ? 0.38 : 0.18 } }}
          onEachFeature={(f, l) => { const z = f as unknown as Zone; l.bindTooltip(z.properties.name); l.on('click', () => onSelect?.(z)) }} />}
        {layers.drains && drains && <GeoJSON data={drains} interactive={false} style={f => {
          const t = f?.properties?.drain_type
          return { color: t === 'primary' ? '#38BDF8' : t === 'secondary' ? '#70E1F5' : '#B1C6DE', weight: t === 'primary' ? 2.8 : t === 'secondary' ? 1.8 : 0.9, opacity: 0.85, interactive: false }
        }} />}
        {layers.history && history.data && <GeoJSON data={history.data} style={f => {
          const n = Number(f?.properties?.report_polygons ?? 0)
          return {color: '#C4B5FD', weight: 0.6, fillColor: n >= 400 ? '#7C3AED' : n >= 250 ? '#A78BFA' : '#DDD6FE', fillOpacity: opacity, interactive: false}
        }} />}
        {layers.wards && wards.data && <GeoJSON data={wards.data} style={{ color: '#B6C9D6', weight: 1.2, fillOpacity: 0, interactive: false }} />}
        {layers.hotspots && hotspots.data?.features.map((f: any, i: number) => {
          const p = f.properties; const [lon, lat] = f.geometry.coordinates
          const c = HOTSPOT_COLORS[p.category] ?? '#FFFFFF'
          return <CircleMarker key={`hotspot-${i}`} center={[lat, lon]} radius={4.5} pathOptions={{color:c,fillColor:c,fillOpacity:0.8,weight:1}}>
            <Popup><div className="text-bg"><b>{p.name || 'Mapped vulnerability point'}</b><br />{String(p.category).replace(/_/g, ' ')}<br />{p.matched_ward ? `${p.corporation} · ${p.matched_ward}` : 'Outside supplied ward boundary'}<br />Historical spatial inventory; not a current flood or a timed event.</div></Popup>
          </CircleMarker>
        })}
        {layers.rain && zones.map(z => { const p = z.properties.location_id != null ? preds[z.properties.location_id] : undefined; const mm = fresh(p) ? p?.rain_3h : null
          return mm != null && z.properties.centroid ? <CircleMarker key={`r${z.id}`} center={z.properties.centroid} radius={4 + Math.min(mm, 60) / 3} pathOptions={{ color: '#7CC8FF', fillColor: '#7CC8FF', fillOpacity: 0.35, weight: 1 }} interactive={false} /> : null })}
        {layers.incidents && incidents.map(i => (
          <CircleMarker key={i.id} center={[i.lat, i.lon]} radius={7} pathOptions={{ color: '#FFB020', fillColor: '#FFB020', fillOpacity: 0.85, weight: 2 }}>
            <Popup><div className="text-bg"><b>{i.severity}</b> · {i.status}{i.is_sample && ' · SAMPLE'}<br />{i.description}</div></Popup>
          </CircleMarker>))}
        {picked && <CircleMarker center={[picked.lat, picked.lon]} radius={8} pathOptions={{ color: '#00E5C3', fillColor: '#00E5C3', fillOpacity: 0.5, weight: 2 }} />}
      </MapContainer>
      {(layers.elevation || layers.slope || layers.landcover || layers.history) && <label className="absolute right-3 bottom-3 z-[1000] bg-bg/90 rounded p-2 text-xs">Reference fill opacity <input type="range" min={0} max={0.9} step={0.05} value={opacity} onChange={e=>setOpacity(+e.target.value)} aria-label="Reference map fill opacity" /></label>}
      <div className="pointer-events-none absolute bottom-3 left-3 z-[1000] rounded-lg border border-line bg-bg/90 p-3">
        <div className="label mb-2">Legend</div><div className="text-xs">Grey: no validated risk estimate</div>
        {(['Low', 'Moderate', 'High', 'Severe'] as const).map(c => <div key={c} className="flex items-center gap-2 text-xs"><span className="h-2.5 w-2.5 rounded-sm" style={{ background: riskColor(c) }} />{c}</div>)}
        {layers.drains && <div className="mt-2 space-y-1 text-xs"><div className="label">Mapped drains</div>{[['Primary','#38BDF8'],['Secondary','#70E1F5'],['Tertiary','#B1C6DE']].map(([name,c]) => <div key={name} className="flex items-center gap-2"><span className="h-0.5 w-4" style={{background:c}} />{name}</div>)}<div className="max-w-[170px] text-[10px] text-muted">OpenCity historical network; not current capacity or flood extent.</div>{drainError ? <div role="status">Drain layer unavailable. Toggle to retry.</div> : !drains ? <div role="status">Loading drainage layer…</div> : null}</div>}
        {layers.history && <div className="mt-2 space-y-1 text-xs"><div className="label">Historical report polygons</div>{[['0–249','#DDD6FE'],['250–399','#A78BFA'],['400+','#7C3AED']].map(([name,c]) => <div key={name} className="flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-sm" style={{background:c}} />{name}</div>)}<div className="max-w-[170px] text-[10px] text-muted">Groundsource 2005–2025, mapped to Dec 2025 wards. Not flood frequency, current floods or risk. {history.error ? 'Unavailable; toggle to retry.' : !history.data ? 'Loading…' : ''}</div></div>}
        {(layers.elevation || layers.slope) && <div className="mt-2 space-y-1 text-xs"><div className="label">{layers.slope ? 'Mean ward slope (°)' : 'Mean ward elevation (m)'}</div>{(layers.slope ? [['< 2','#B8E186'],['2–< 4','#65BCA8'],['≥ 4','#256C99']] : [['< 850','#A6D96A'],['850–< 900','#D8B365'],['≥ 900','#8C510A']]).map(([name,c]) => <div key={name} className="flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-sm" style={{background:c}} />{name}</div>)}<div className="max-w-[170px] text-[10px] text-muted">30 m DEM-derived ward means. Not flood risk or active model features. {terrain.error ? 'Unavailable; toggle to retry.' : !terrain.data ? 'Loading…' : ''}</div></div>}
        {layers.landcover && <div className="mt-2 space-y-1 text-xs"><div className="label">Built-up land (2021)</div>{[['< 30%','#FEE8C8'],['30–< 60%','#FDBB84'],['≥ 60%','#B30000']].map(([name,c]) => <div key={name} className="flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-sm" style={{background:c}} />{name}</div>)}<div className="max-w-[170px] text-[10px] text-muted">ESA WorldCover 2021, CC BY 4.0. Ward pixel fraction, not imperviousness or flood risk. {landcover.error ? 'Unavailable; toggle to retry.' : !landcover.data ? 'Loading…' : ''}</div></div>}
        {layers.wards && <div className="mt-2 max-w-[170px] text-[10px] text-muted">GBA ward outlines (Dec 2025, NOTF; display copy). {wards.error ? 'Unavailable; toggle to retry.' : !wards.data ? 'Loading…' : 'Not model zones.'}</div>}
        {layers.hotspots && <div className="mt-2 space-y-1 text-xs"><div className="label">Historical mapped locations</div>{Object.entries(HOTSPOT_COLORS).map(([cat,c]) => <div key={cat} className="flex items-center gap-2"><span className="h-2 w-2 rounded-full" style={{background:c}} />{cat.replace(/_/g,' ')}</div>)}<div className="max-w-[170px] text-[10px] text-muted">KSRSAC / OpenCity. Not live incidents. {hotspots.error ? 'Unavailable; toggle to retry.' : !hotspots.data ? 'Loading…' : ''}</div></div>}
        <div className="mt-2 max-w-[170px] text-[10px] leading-snug text-muted">Colour requires a fresh non-experimental model result. Grey means unavailable; demo zones are illustrative.</div>
      </div>
    </div>
  )
}
