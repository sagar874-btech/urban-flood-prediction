import { FormEvent, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, ApiError, downloadAuth } from '../api/client'
import { isStaff, useAuth } from '../hooks/useAuth'
import { useApi } from '../hooks/useApi'
import FloodMap from '../maps/FloodMap'
import { DataBadge, Label, Notice, PageHead, Panel } from '../components/ui'
import type { Incident, Paged, Zone } from '../types'
import { fmtTime } from '../utils/format'

const MAX_MB = 5, TYPES = ['image/jpeg', 'image/png', 'image/webp']

export default function Incidents() {
  const { token, role } = useAuth()
  const [q, setQ] = useState(''); const [sev, setSev] = useState(''); const [st, setSt] = useState('')
  const list = useApi<Paged<Incident>>(`/incidents?page_size=200${q ? `&q=${encodeURIComponent(q)}` : ''}${sev ? `&severity=${sev}` : ''}${st ? `&status=${st}` : ''}`)
  const zones = useApi<{ features: Zone[] }>('/flood-zones')
  const [pt, setPt] = useState<{ lat: number; lon: number } | null>(null)
  const [msg, setMsg] = useState<{ t: 'error' | 'info'; m: string } | null>(null)

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault(); setMsg(null)
    const f = new FormData(e.currentTarget); const img = f.get('image') as File
    if (img && img.size) { if (!TYPES.includes(img.type)) return setMsg({ t: 'error', m: 'Image must be JPEG, PNG or WebP.' }); if (img.size > MAX_MB * 1048576) return setMsg({ t: 'error', m: `Image must be under ${MAX_MB} MB.` }) } else f.delete('image')
    f.set('occurred_at', new Date(f.get('occurred_at') as string).toISOString())
    try { await api.postForm('/incidents', f); setMsg({ t: 'info', m: 'Submitted. A moderator will review it before it appears publicly.' }); list.refetch(); (e.target as HTMLFormElement).reset() }
    catch (err) { setMsg({ t: 'error', m: (err as ApiError).message }) }
  }
  const moderate = async (id: number, status: string) => { try { await api.patch(`/incidents/${id}`, { status }); list.refetch() } catch (e) { setMsg({ t: 'error', m: (e as ApiError).message }) } }

  return (
    <div>
      <PageHead eyebrow="Incidents" title={<>Report the <span className="text-accent">water.</span></>}>Citizen reports are reviewed before they appear publicly. Reporter identity is never shown. Click the map to set the location.</PageHead>
      <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
        <div className="space-y-4">
          <FloodMap zones={zones.data?.features ?? []} incidents={list.data?.items ?? []} layers={{ zones: true, risk: false, rain: false, incidents: true }} onMapClick={(lat, lon) => setPt({ lat, lon })} picked={pt} height={460} />
          <div className="flex flex-wrap gap-3">
            <input className="input !w-56" placeholder="Search description" value={q} onChange={e => setQ(e.target.value)} aria-label="Search incidents" />
            <select className="input !w-40" value={sev} onChange={e => setSev(e.target.value)} aria-label="Severity"><option value="">Any severity</option>{['Low', 'Moderate', 'High', 'Severe'].map(s => <option key={s}>{s}</option>)}</select>
            {isStaff(role) && <button className="btn-ghost !py-2" title="Candidate incident observations; start and end times must be verified before training" onClick={() => downloadAuth('/incidents/export-events.csv', 'incident_events.csv').catch(e => setMsg({ t: 'error', m: e.message }))}>Export candidate CSV</button>}
            <select className="input !w-40" value={st} onChange={e => setSt(e.target.value)} aria-label="Status"><option value="">Any status</option>{['pending', 'validated', 'rejected', 'resolved'].map(s => <option key={s}>{s}</option>)}</select>
          </div>
          <Panel title={`Incidents (${list.data?.total ?? 0})`}>
            {list.data?.items.map(i => <div key={i.id} className="row !grid-cols-[110px_1fr_auto]"><span className="pill w-fit">{i.status}</span><div><p>{i.description} {i.is_sample && <DataBadge kind="sample" />}</p><Label>{i.severity} · {fmtTime(i.occurred_at)} · {i.lat.toFixed(3)}, {i.lon.toFixed(3)}</Label>{i.image_url && (isStaff(role) && i.status === "pending" ? <button className="ml-2 text-xs text-accent" onClick={() => downloadAuth(`/incidents/${i.id}/image`, `incident-${i.id}.jpg`).catch(e => setMsg({t:"error",m:e.message}))}>Review photo</button> : <a className="ml-2 text-xs text-accent" href={i.image_url} target="_blank" rel="noreferrer">photo</a>)}</div>
              {isStaff(role) && <div className="flex gap-1">{['validated', 'rejected', 'resolved'].map(s => <button key={s} className="btn-ghost !px-2 !py-1 text-xs" onClick={() => moderate(i.id, s)}>{s}</button>)}</div>}</div>)}
            {list.data?.items.length === 0 && <p className="p-5 text-muted">No incidents match.</p>}
          </Panel>
        </div>
        <Panel title="Report an incident">
          {!token ? <div className="space-y-3 p-5"><p className="text-muted">Sign in to submit a report.</p><Link className="btn-primary" to="/login">Sign in</Link></div> :
            <form onSubmit={submit} className="space-y-3 p-5">
              <div className="grid grid-cols-2 gap-3"><label><Label>Latitude</Label><input name="lat" type="number" step="any" min={-90} max={90} required className="input mt-1" value={pt?.lat ?? ''} onChange={e => setPt({ lat: +e.target.value, lon: pt?.lon ?? 0 })} /></label>
                <label><Label>Longitude</Label><input name="lon" type="number" step="any" min={-180} max={180} required className="input mt-1" value={pt?.lon ?? ''} onChange={e => setPt({ lat: pt?.lat ?? 0, lon: +e.target.value })} /></label></div>
              <label className="block"><Label>When</Label><input name="occurred_at" type="datetime-local" required className="input mt-1" max={new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16)} /></label>
              <label className="block"><Label>Severity</Label><select name="severity" className="input mt-1">{['Low', 'Moderate', 'High', 'Severe'].map(s => <option key={s}>{s}</option>)}</select></label>
              <label className="block"><Label>Description</Label><textarea name="description" required minLength={10} maxLength={1000} rows={4} className="input mt-1" placeholder="What did you see? Avoid personal details." /></label>
              <label className="block"><Label>Photo (optional · JPEG/PNG/WebP · max {MAX_MB} MB)</Label><input name="image" type="file" accept={TYPES.join(',')} className="input mt-1" /></label>
              {msg && <Notice tone={msg.t}>{msg.m}</Notice>}
              <button className="btn-primary w-full">SUBMIT REPORT</button>
            </form>}
        </Panel>
      </div>
    </div>
  )
}
