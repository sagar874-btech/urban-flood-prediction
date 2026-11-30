import { FormEvent, useState } from 'react'
import { api, ApiError } from '../api/client'
import { isStaff, useAuth } from '../hooks/useAuth'
import { useApi } from '../hooks/useApi'
import { DataBadge, Label, Notice, PageHead, Panel, RiskBadge } from '../components/ui'
import { EmergencyPanel, Subscribe } from '../components/Public'
import type { Alert, Paged } from '../types'
import { fmtTime } from '../utils/format'

const SRC: Record<string, any> = { official: 'official', weather_threshold: 'model', model_prediction: 'model' }

export default function Alerts() {
  const { role } = useAuth()
  const [status, setStatus] = useState(''); const [sev, setSev] = useState(''); const [src, setSrc] = useState('')
  const qs = `/alerts?page_size=100${status ? `&status=${status}` : ''}${sev ? `&severity=${sev}` : ''}${src ? `&source_type=${src}` : ''}`
  const list = useApi<Paged<Alert>>(qs, { pollMs: 60000 }); const rules = useApi<any[]>('/alerts/rules')
  const health = useApi<{scheduler?: {last_run?: string; weather_ok?: number; weather_failed?: number; model_failed?: number}}>('/health', { pollMs: 60000 })
  const scan = health.data?.scheduler
  const [msg, setMsg] = useState('')
  const ack = async (id: number) => { try { await api.patch(`/alerts/${id}/acknowledge`, {}); list.refetch() } catch (e) { setMsg((e as ApiError).message) } }
  async function advisory(e: FormEvent<HTMLFormElement>) {
    e.preventDefault(); const f = new FormData(e.currentTarget); setMsg('')
    try { await api.post('/alerts/official', { area_name: f.get('area'), severity: f.get('sev'), message: f.get('msg'), source_url: f.get('url'), external_id: f.get('external_id'), issuer: f.get('issuer'), source_issued_at: new Date(String(f.get('source_issued_at'))).toISOString(), valid_from: new Date(String(f.get('valid_from'))).toISOString(), source_reviewed: f.get('source_reviewed') === 'on', valid_until: new Date(String(f.get('valid_until'))).toISOString() }); list.refetch(); (e.target as HTMLFormElement).reset() }
    catch (err) { setMsg((err as ApiError).message) }
  }
  const expire = async (id: number) => { try { await api.patch(`/alerts/${id}/expire`, {}); list.refetch() } catch (e) { setMsg((e as ApiError).message) } }
  async function addRule(e: FormEvent<HTMLFormElement>) {
    e.preventDefault(); const f = new FormData(e.currentTarget); setMsg('')
    try { await api.post('/alerts/rules', { name: f.get('name'), metric: f.get('metric'), threshold: +(f.get('threshold') as string), severity: f.get('severity'), source_type: f.get('metric') === 'risk_score' ? 'model_prediction' : 'weather_threshold', notify_email: f.get('email') || null }); rules.refetch(); (e.target as HTMLFormElement).reset() }
    catch (err) { setMsg((err as ApiError).message) }
  }
  return (
    <div>
      <PageHead eyebrow="Alerts" title={<>Know <span className="text-accent">first.</span></>}>Every alert states its source: official warning, weather threshold or model prediction. Weather alerts use Open-Meteo model analysis and project thresholds, not official warnings. Official advisories may be republished manually by an administrator.</PageHead>
      <div className="mb-4"><Notice>{scan?.last_run ? `Last monitoring cycle: ${fmtTime(scan.last_run)}. Weather checks: ${scan.weather_ok ?? 0} successful, ${scan.weather_failed ?? 0} failed. Model failures: ${scan.model_failed ?? 0}.` : 'No completed monitoring cycle reported yet. Check that the backend scheduler is enabled.'} No alerts is not an all-clear.</Notice></div>
      <div className="mb-4 flex flex-wrap gap-3">
        {([['Status', status, setStatus, ['active', 'acknowledged', 'expired']], ['Severity', sev, setSev, ['Moderate', 'High', 'Severe']], ['Source', src, setSrc, ['model_prediction', 'weather_threshold', 'official']]] as const).map(([l, v, set, opts]) => (
          <label key={l}><Label>{l}</Label><select className="input mt-1 !w-44" value={v} onChange={e => set(e.target.value)}><option value="">All</option>{opts.map(o => <option key={o}>{o}</option>)}</select></label>))}
      </div>
      {msg && <div className="mb-4"><Notice tone="error">{msg}</Notice></div>}
      <div className="space-y-3">
        {list.data?.items.length === 0 && <Panel><p className="p-6 text-muted">No alerts match. Alerts appear when a scheduled zone check meets a configured threshold. No alerts does not mean conditions are safe.</p></Panel>}
        {list.data?.items.map(a => (
          <article key={a.id} className="panel grid gap-4 p-5 md:grid-cols-[1fr_auto]">
            <div className="space-y-2">
              <div className="flex flex-wrap items-center gap-2"><RiskBadge category={a.severity} /><DataBadge kind={SRC[a.source_type] ?? 'model'} label={a.data_source} />{a.experimental && <DataBadge kind="experimental" />}<span className="pill text-muted">{a.status}</span></div>
              <h2 className="text-xl font-semibold">{a.area_name}</h2><p>{a.trigger_reason}</p><p className="text-muted">Action: {a.recommended_action}</p>
              <Label>Issued {fmtTime(a.issued_at)} · updated {fmtTime(a.updated_at)}</Label>
              {a.weather_as_of && <Label>Weather as of {fmtTime(a.weather_as_of)}</Label>}
              {a.freshness === 'stale_or_unknown' && <Notice>Weather evidence is stale or unavailable; this retained alert is not a new warning.</Notice>}
              {a.valid_until && <Label>{a.advisory_issuer ?? "Advisory"} · reference {a.advisory_reference} · valid until {fmtTime(a.valid_until)}</Label>}
            </div>
            <div className="flex gap-2 self-start">{isStaff(role) && a.status === 'active' && <button className="btn-ghost" onClick={() => ack(a.id)}>ACKNOWLEDGE</button>}{role === 'admin' && a.status !== 'expired' && <button className="btn-ghost" onClick={() => expire(a.id)}>EXPIRE</button>}</div>
          </article>))}
      </div>
      <div className="mt-10 grid gap-6 lg:grid-cols-2"><Subscribe /><EmergencyPanel /></div>
      <Panel title="Alert rules" className="mt-8" right={<Label>Threshold-based · configurable</Label>}>
        {rules.data?.map(r => <div key={r.id} className="row"><Label>{r.severity}</Label><span>{r.name} — <span className="font-mono text-sm">{r.metric} ≥ {r.threshold}</span> <span className="text-muted">({r.source_type})</span></span></div>)}
        {role === 'admin' ? <form onSubmit={addRule} className="grid gap-3 border-t border-line p-5 md:grid-cols-6">
          <input name="name" className="input md:col-span-2" placeholder="Rule name" required minLength={3} />
          <select name="metric" className="input"><option value="risk_score">risk_score</option><option value="rain_1h">rain_1h</option><option value="rain_3h">rain_3h</option><option value="rain_24h">rain_24h</option></select>
          <input name="threshold" type="number" step="0.1" min="0.1" className="input" placeholder="Threshold" required />
          <select name="severity" className="input"><option>Moderate</option><option>High</option><option>Severe</option></select>
          <input name="email" type="email" className="input md:col-span-3" placeholder="Notify email (optional, needs SMTP)" />
          <button className="btn-primary md:col-span-3">ADD RULE</button></form>
          : <p className="border-t border-line p-5 text-sm text-muted">Sign in as an administrator to add or change rules.</p>}
      </Panel>
      {role === 'admin' && <Panel title="Publish an official advisory" className="mt-6" right={<DataBadge kind="official" />}>
        <form onSubmit={advisory} className="grid gap-3 p-5 md:grid-cols-6">
          <input name="area" className="input md:col-span-2" placeholder="Area (e.g. Bellandur or Bengaluru)" required minLength={2} />
          <select name="sev" className="input md:col-span-1"><option>Moderate</option><option>High</option><option>Severe</option></select>
          <input name="url" type="url" className="input md:col-span-3" placeholder="HTTPS source URL (approved authority)" required pattern="https://.+" />
          <label className="md:col-span-3"><Label>Official advisory reference</Label><input name="external_id" className="input" required maxLength={160} /></label>
          <label className="md:col-span-3"><Label>Issuing authority</Label><input name="issuer" className="input" required maxLength={120} /></label>
          <label className="md:col-span-2"><Label>Issued (local time)</Label><input name="source_issued_at" type="datetime-local" className="input" required /></label>
          <label className="md:col-span-2"><Label>Valid from (local time)</Label><input name="valid_from" type="datetime-local" className="input" required /></label>
          <label className="md:col-span-2"><Label>Valid until (local time)</Label><input name="valid_until" type="datetime-local" className="input" required /></label>
          <textarea name="msg" className="input md:col-span-6" rows={3} placeholder="Summarise the official warning in your own words (10–600 chars)" required minLength={10} maxLength={600} />
          <label className="md:col-span-6 flex gap-2 items-center"><input type="checkbox" name="source_reviewed" required /> I checked the authority, original advisory, validity and wording.</label>
          <button className="btn-primary md:col-span-6">PUBLISH ADVISORY</button>
          <p className="text-xs text-muted md:col-span-6">Only republish warnings from an official body. The source link is shown with the alert and subscribers are emailed (if SMTP is set up).</p>
        </form></Panel>}
    </div>
  )
}
