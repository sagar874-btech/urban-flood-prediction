import { useApi } from '../hooks/useApi'
import { DataBadge, Label, PageHead, Panel } from '../components/ui'
import { fmtTime } from '../utils/format'

export default function About() {
  const ds = useApi<any[]>('/data-sources/status')
  const prov=useApi<{features:{path:string;meaning:string;source:string;sha256:string}[];warning:string}>('/research/provenance')
  return (
    <div className="space-y-6">
      <PageHead eyebrow="About" title={<>How to read <span className="text-accent">this.</span></>}>FLOODWATCH AI is a university mini-project: a GIS-integrated machine-learning framework for urban flood risk and alerting, starting with Bengaluru.</PageHead>
      <Panel title="Data labels used across the app">
        {([['live', 'Open-Meteo model analysis for recent hours — not rain-gauge observations.'], ['forecast', 'Future hourly rainfall from the weather provider.'], ['model', 'Output of the trained model, as a calibrated probability.'], ['experimental', 'Model not independently validated for operational warnings. Synthetic, rain-nowcast or flood-event training provenance is shown separately.'], ['sample', 'Illustrative records shipped for local testing.'], ['cached', 'Served from cache; may be minutes old.'], ['official', 'An official warning — none are integrated yet.']] as const).map(([k, v]) => <div key={k} className="row"><DataBadge kind={k} /><p>{v}</p></div>)}
      </Panel>
      <Panel title="Data sources" right={<Label>Live status from the API</Label>}>
        {ds.error && <p className="p-5 text-muted">{ds.error.message}</p>}
        {ds.data?.map(d => <div key={d.key} className="row !grid-cols-[170px_1fr]"><Label>{d.key}</Label><div><p>{d.name} <span className="pill ml-2">{d.status}</span></p><p className="text-sm text-muted">{[d.license, d.attribution].filter(Boolean).join(' · ')}{d.last_success_at && ` · last success ${fmtTime(d.last_success_at)}`}{d.last_error && ` · last error: ${d.last_error}`}</p></div></div>)}
      </Panel>
      <Panel title="Research dataset provenance"><p className="p-4 text-sm text-muted">{prov.data?.warning}</p>{prov.data?.features.map(f=><div className="row" key={f.path}><Label>{f.path}</Label><div>{f.meaning}<p className="break-all text-xs text-muted">{f.source} · SHA-256 {f.sha256}</p></div></div>)}</Panel>
      <Panel title="Safety notice"><p className="p-5">This application is an educational demonstration. It is not an official warning system and must not be used for life-safety decisions. Follow advisories from IMD, KSNDMC and BBMP, and call local emergency services in an emergency.</p></Panel>
    </div>
  )
}
