import { useMemo, useState } from 'react'
import { Download } from 'lucide-react'
import { api } from '../api/client'
import { useApi } from '../hooks/useApi'
import FloodMap from '../maps/FloodMap'
import { BarSeries, LineSeries } from '../charts/charts'
import { DataBadge, Label, Notice, PageHead, Panel } from '../components/ui'
import type { Incident, Paged, Zone } from '../types'
import { download } from '../utils/format'

export default function History() {
  const zones = useApi<{ features: Zone[] }>('/flood-zones')
  const [zid, setZid] = useState<number | null>(null)
  const [start, setStart] = useState(''); const [end, setEnd] = useState(''); const [sev, setSev] = useState('')
  const z = zones.data?.features.find(f => f.id === (zid ?? zones.data?.features[0]?.id)); const c = z?.properties.centroid
  const rq = c ? `/analytics/rainfall?lat=${c[0]}&lon=${c[1]}${start ? `&start=${start}` : ''}${end ? `&end=${end}` : ''}` : null
  const rain = useApi<any>(rq)
  const evq = `/analytics/flood-history?page_size=200${sev ? `&severity=${sev}` : ''}${start ? `&since=${start}` : ''}${end ? `&until=${end}` : ''}`
  const ev = useApi<Paged<any>>(evq)
  const [reportPage,setReportPage] = useState(1)
  const reports = useApi<Paged<any>>(`/research/reports?page=${reportPage}&page_size=50${start ? `&since=${start}` : ''}${end ? `&until=${end}` : ''}`)
  const models = useApi<any[]>('/models')
  const series: any[] = (rain.data?.series ?? []).map((r: any) => ({ d: r.date, mm: r.precipitation_mm }))
  const monthly = useMemo(() => { const m: Record<string, { sum: number; missing: boolean }> = {}; for (const r of series) { const k = r.d.slice(0, 7); const a = m[k] ??= { sum: 0, missing: false }; if (typeof r.mm !== "number" || !Number.isFinite(r.mm)) a.missing = true; else a.sum += r.mm }; return Object.entries(m).map(([k, v]) => ({ m: k, mm: v.missing ? null : +v.sum.toFixed(1) })) }, [rain.data])
  const asIncidents: Incident[] = (ev.data?.items ?? []).map(e => ({ id: e.id, lat: e.lat, lon: e.lon, occurred_at: e.date, severity: e.severity, description: e.name, status: 'historical', is_sample: e.is_sample, image_url: null }))

  return (
    <div>
      <PageHead eyebrow="Historical data" title={<>What the rain <span className="text-accent">did.</span></>}>Rainfall comes from Open-Meteo reanalysis (not gauges). Groundsource inventory is shown separately from verified or optional sample events. Report dates and extents are not verified flood observations.</PageHead>
      <div className="panel mb-6 grid gap-4 p-5 md:grid-cols-4">
        <label><Label>Area</Label><select className="input mt-2" value={z?.id ?? ''} onChange={e => setZid(+e.target.value)}>{zones.data?.features.map(f => <option key={f.id} value={f.id}>{f.properties.name}</option>)}</select></label>
        <label><Label>From</Label><input type="date" className="input mt-2" value={start} onChange={e => {setStart(e.target.value);setReportPage(1)}} /></label>
        <label><Label>To</Label><input type="date" className="input mt-2" value={end} onChange={e => {setEnd(e.target.value);setReportPage(1)}} /></label>
        <label><Label>Event severity</Label><select className="input mt-2" value={sev} onChange={e => setSev(e.target.value)}><option value="">All</option>{['unknown', 'Low', 'Moderate', 'High', 'Severe'].map(s => <option key={s}>{s}</option>)}</select></label>
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <Panel title="Daily rainfall" right={<DataBadge kind="reanalysis" />}><div className="p-4">{series.length ? <LineSeries data={series} x="d" y="mm" /> : <p className="p-4 text-muted">{rain.loading ? 'Loading…' : rain.error?.message ?? 'No data'}</p>}</div></Panel>
        <Panel title="Monthly totals · returned dates only" right={<DataBadge kind="reanalysis" />}><div className="p-4">{monthly.length ? <BarSeries data={monthly} x="m" y="mm" /> : <p className="p-4 text-muted">No data</p>}</div></Panel>
        <Panel title="Flood-event hotspots" right={<DataBadge kind="reanalysis" label="Reported locations / optional demo" />}><div className="p-3"><FloodMap zones={zones.data?.features ?? []} incidents={asIncidents} layers={{ zones: true, risk: false, rain: false, incidents: true, history: true }} height={360} zoom={10} /></div></Panel>
        <div className="space-y-6">
          <Panel title="Prediction vs. observation"><div className="p-5"><Notice tone="info">Not available. Comparing predictions with outcomes needs verified flood observations, which this project does not yet have. Real observed data must be imported first.</Notice></div></Panel>
          <Panel title="Model versions">{models.data?.length ? models.data.map(m => <div key={m.id} className="row"><Label>{m.version}</Label><span>{m.name} <DataBadge kind={m.experimental ? 'experimental' : 'model'} /></span></div>) : <p className="p-5 text-muted">No model registered.</p>}</Panel>
        </div>
      </div>
      <Panel title={`Groundsource report inventory (${reports.data?.total ?? 0})`} className="mt-6"><div className="p-4 text-sm text-muted">Reported polygons, not confirmed independent floods. Date filters apply to report starts; severity is unknown. The archive map displays all years.</div>{reports.error && <Notice>{reports.error.message}</Notice>}<div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr><th className="p-3">Start</th><th>End</th><th>Reported area (km²)</th><th>Intersecting wards</th></tr></thead><tbody>{reports.data?.items.map(x=><tr key={x.uuid} className="border-t border-line"><td className="p-3">{x.start_date}</td><td>{x.end_date}</td><td>{Number(x.source_area_km2).toFixed(2)}</td><td>{x.ward_matches}</td></tr>)}</tbody></table></div><div className="flex gap-4 p-4"><button className="btn-ghost" disabled={reportPage<=1} onClick={()=>setReportPage(p=>p-1)}>Previous</button><span>Page {reportPage}</span><button className="btn-ghost" disabled={!reports.data || reportPage*50>=reports.data.total} onClick={()=>setReportPage(p=>p+1)}>Next</button></div></Panel>
      <Panel title={`Flood events (${ev.data?.total ?? 0})`} className="mt-6" right={<button className="btn-ghost !px-3 !py-1.5 text-sm" onClick={() => download(api.url('/analytics/flood-history?format=csv'))}><Download className="h-4 w-4" /> CSV</button>}>
        <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr className="label">{['Date', 'Event', 'Severity', 'Source'].map(h => <th key={h} className="px-5 py-3 font-normal">{h}</th>)}</tr></thead><tbody>{ev.data?.items.map(e => <tr key={e.id} className="border-t border-line"><td className="px-5 py-2">{e.date}</td><td className="px-5 py-2">{e.name} {e.is_sample && <DataBadge kind="sample" />}</td><td className="px-5 py-2">{e.severity}</td><td className="px-5 py-2 text-muted">{e.source}</td></tr>)}</tbody></table></div>
      </Panel>
    </div>
  )
}
