import { useMemo, useState } from 'react'
import { Download } from 'lucide-react'
import { api, ApiError } from '../api/client'
import { useApi } from '../hooks/useApi'
import { BarSeries } from '../charts/charts'
import { DataBadge, Label, Notice, PageHead, Panel, RiskBadge, Spinner, humanize } from '../components/ui'
import type { Paged, Prediction, Zone } from '../types'
import { download, fmtTime, riskColor } from '../utils/format'

export default function Predictions() {
  const zones = useApi<{ features: Zone[] }>('/flood-zones')
  const [zid, setZid] = useState<number | null>(null)
  const zone = zones.data?.features.find(z => z.id === (zid ?? zones.data?.features[0]?.id))
  const c = zone?.properties.centroid
  const q = c ? `lat=${c[0]}&lon=${c[1]}` : null
  const fc = useApi<any>(q ? `/weather/forecast?${q}` : null)
  const past = useApi<any>(q ? `/analytics/rainfall?${q}` : null)
  const [page,setPage] = useState(1)
  const hist = useApi<Paged<Prediction>>(`/predictions?page_size=25&page=${page}`)
  const perf = useApi<any>('/analytics/model-performance')
  const [res, setRes] = useState<Prediction | null>(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState('')

  const horizons = useMemo(() => {
    const h: any[] = fc.data?.hourly ?? []
    return [3, 6, 12, 24].map(n => {
      const rows = h.slice(0, n)
      const complete = rows.length === n && rows.every(r => typeof r.precipitation_mm === 'number' && Number.isFinite(r.precipitation_mm))
      return { n, mm: complete ? +rows.reduce((a, r) => a + r.precipitation_mm, 0).toFixed(1) : null }
    })
  }, [fc.data])
  const next24 = (fc.data?.hourly ?? []).slice(0, 24).map((r: any) => ({ t: r.time.slice(11, 16), mm: r.precipitation_mm }))
  const last30 = (past.data?.series ?? []).slice(-30).map((r: any) => ({ d: r.date.slice(5), mm: r.precipitation_mm }))

  async function run() {
    if (!c) return; setBusy(true); setErr(''); setRes(null)
    try { setRes(await api.post<Prediction>('/predictions', { lat: c[0], lon: c[1] })); hist.refetch() } catch (e) { setErr((e as ApiError).message) } finally { setBusy(false) }
  }
  const m = perf.data?.metrics_test

  return (
    <div>
      <PageHead eyebrow="Predictions" title={<>Risk, <span className="text-accent">scored.</span></>}>The active research model estimates its labelled target over the next 3 hours. An experimental heavy-rain model is not a flood model. Risk bands are not estimates of water depth or impact. Longer horizons show rainfall forecasts only.</PageHead>
      <div className="grid gap-6 lg:grid-cols-[1fr_1.2fr]">
        <div className="space-y-6">
          <Panel title="Run a prediction"><div className="space-y-4 p-5">
            <label className="block"><Label>Location</Label><select className="input mt-2" value={zone?.id ?? ''} onChange={e => { setZid(+e.target.value); setRes(null) }}>{zones.data?.features.map(z => <option key={z.id} value={z.id}>{z.properties.name}</option>)}</select></label>
            <label className="block"><Label>Horizon</Label><select className="input mt-2" defaultValue="3"><option value="3">3 h — model risk score</option><option disabled>6 / 12 / 24 h — rainfall forecast only (no validated model)</option></select></label>
            <button className="btn-primary w-full" onClick={run} disabled={busy || !c}>{busy && <Spinner />} RUN RESEARCH DEMO</button>
            {err && <Notice tone="error">{err}</Notice>}
          </div></Panel>
          {res && <Panel title="Result" right={<DataBadge kind={res.experimental ? 'experimental' : 'model'} />}><div className="space-y-4 p-5">
            <div className="flex items-end justify-between"><div className="font-display text-7xl font-bold" style={{ color: riskColor(res.category) }}>{res.risk_score.toFixed(0)}<span className="text-2xl text-muted">/100</span></div><RiskBadge category={res.category} /></div>
            {res.experimental && <Notice>{res.disclaimer ?? "Experimental model; not validated for operational flood warnings."}</Notice>}
            <ul className="space-y-1 text-sm">{res.factors.map(f => <li key={f.feature} className="flex justify-between border-b border-line/50 py-1"><span>{humanize(f.feature)}</span><span className="font-mono text-xs text-muted">{f.contribution >= 0 ? '+' : ''}{(f.contribution * 100).toFixed(1)} pts</span></li>)}</ul>
            <Label>Weather as of {fmtTime(res.weather_as_of)} · saved as #{res.id}</Label>
            {res.provenance && <p className="text-xs text-muted">Weather: {res.provenance.weather_provider} model analysis{res.provenance.weather_cached ? " (cached)" : ""}. Terrain: {res.provenance.static_source}. {res.provenance.static_assignment === "nearest_zone_approximation" ? `Nearest-zone estimate (${res.provenance.static_distance_km ?? "unknown"} km from centre).` : ""}</p>}
          </div></Panel>}
          <Panel title="Forecast rainfall by horizon" right={<DataBadge kind="forecast" />}>
            {fc.error ? <div className="p-5"><Notice>{fc.error.message}</Notice></div> : horizons.map(h => <div key={h.n} className="row"><Label>Next {h.n} h</Label><span>{fc.loading ? '…' : h.mm == null ? 'Unavailable' : `${h.mm} mm`}</span></div>)}
          </Panel>
        </div>
        <div className="space-y-6">
          <Panel title="Predicted rainfall · next 24 h" right={<DataBadge kind="forecast" />}><div className="p-4">{next24.length ? <BarSeries data={next24} x="t" y="mm" color="#7CC8FF" /> : <p className="p-4 text-muted">{fc.loading ? 'Loading…' : 'Forecast unavailable.'}</p>}</div></Panel>
          <Panel title="Historical rainfall · last 30 days" right={<DataBadge kind="reanalysis" />}><div className="p-4">{last30.length ? <BarSeries data={last30} x="d" y="mm" /> : <p className="p-4 text-muted">{past.loading ? 'Loading…' : past.error?.message ?? 'No data.'}</p>}</div></Panel>
          <Panel title="Model evaluation (held-out test)" right={perf.data && <DataBadge kind={perf.data.experimental ? 'experimental' : 'model'} label={perf.data.data_kind === 'synthetic' ? 'Synthetic data' : 'Experimental data'} />}>
            {!m ? <p className="p-5 text-muted">{perf.error?.message ?? 'Loading…'}</p> : <div className="grid grid-cols-3 gap-px bg-line">{[['Recall', m.recall], ['Precision', m.precision], ['F1', m.f1], ['ROC-AUC', m.roc_auc], ['Average precision', m.average_precision ?? m.pr_auc], ['Miss rate', m.false_negative_rate]].map(([k, v]: any) => <div key={k} className="bg-card p-4"><Label>{k}</Label><div className="mt-1 font-display text-2xl">{(v * 100).toFixed(1)}%</div></div>)}</div>}
          </Panel>
        </div>
      </div>
      <Panel title="Prediction history" className="mt-6" right={<button className="btn-ghost !px-3 !py-1.5 text-sm" onClick={() => download(api.url('/predictions/export.csv'))}><Download className="h-4 w-4" /> CSV</button>}>
        <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr className="label">{['When', 'Lat / Lon', 'Score', 'Category', 'Model', 'Type'].map(h => <th key={h} className="px-5 py-3 font-normal">{h}</th>)}</tr></thead>
          <tbody>{hist.data?.items.map(p => <tr key={p.id} className="border-t border-line"><td className="px-5 py-2">{fmtTime(p.created_at)}</td><td className="px-5 py-2 font-mono text-xs">{p.lat.toFixed(3)}, {p.lon.toFixed(3)}</td><td className="px-5 py-2">{p.risk_score.toFixed(0)}</td><td className="px-5 py-2"><RiskBadge category={p.category} /></td><td className="px-5 py-2 font-mono text-xs">{p.model_version}</td><td className="px-5 py-2"><DataBadge kind={p.experimental ? 'experimental' : 'model'} /></td></tr>)}
            {hist.data?.items.length === 0 && <tr><td colSpan={6} className="px-5 py-6 text-muted">No predictions saved yet.</td></tr>}</tbody></table></div><div className="flex gap-4 p-4"><button className="btn-ghost" disabled={page<=1} onClick={()=>setPage(p=>p-1)}>Previous</button><span>Page {page}</span><button className="btn-ghost" disabled={!hist.data || page*25>=hist.data.total} onClick={()=>setPage(p=>p+1)}>Next</button></div>
      </Panel>
    </div>
  )
}
