import { FormEvent, useState } from 'react'
import { BellRing, PhoneCall } from 'lucide-react'
import { api, ApiError } from '../api/client'
import { useApi } from '../hooks/useApi'
import { Label, Notice, Panel, Spinner } from './ui'
import type { Zone } from '../types'

export function Subscribe() {
  const zones = useApi<{ features: Zone[] }>('/flood-zones')
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<{ t: 'info' | 'error'; m: string } | null>(null)
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault(); setBusy(true); setMsg(null); const f = new FormData(e.currentTarget); const loc = f.get('loc') as string
    try {
      const r = await api.post<any>('/subscriptions', { email: f.get('email'), location_id: loc ? +loc : null, min_severity: f.get('sev') })
      setMsg({ t: 'info', m: r.message }); (e.target as HTMLFormElement).reset()
    } catch (err) { setMsg({ t: 'error', m: (err as ApiError).message }) } finally { setBusy(false) }
  }
  return (
    <Panel title="Get alerts by email" right={<BellRing className="h-4 w-4 text-accent" />}>
      <form onSubmit={submit} className="space-y-3 p-5">
        <label className="block"><Label>Email</Label><input name="email" type="email" required autoComplete="email" className="input mt-1" /></label>
        <div className="grid grid-cols-2 gap-3">
          <label><Label>Area</Label><select name="loc" className="input mt-1"><option value="">All areas</option>{zones.data?.features.map(z => <option key={z.id} value={z.properties.location_id ?? ''}>{z.properties.name}</option>)}</select></label>
          <label><Label>Minimum level</Label><select name="sev" className="input mt-1" defaultValue="High"><option>Moderate</option><option>High</option><option>Severe</option></select></label>
        </div>
        {msg && <Notice tone={msg.t}>{msg.m}</Notice>}
        <button className="btn-primary w-full" disabled={busy}>{busy && <Spinner />} SUBSCRIBE</button>
        <p className="text-xs text-muted">We only use your email to send alerts. Every email has an unsubscribe link. Experimental-model alerts are never emailed.</p>
      </form>
    </Panel>
  )
}

export function EmergencyPanel() {
  return (
    <Panel title="In an emergency" right={<PhoneCall className="h-4 w-4 text-accent" />}>
      {[['112', 'National emergency number'], ['108', 'Ambulance'], ['101', 'Fire and rescue']].map(([n, d]) => (
        <div key={n} className="row"><a href={`tel:${n}`} className="font-display text-3xl font-bold text-accent">{n}</a><span>{d}</span></div>))}
      <p className="px-5 py-4 text-sm text-muted">Never walk or drive through flowing or standing floodwater. Move to higher ground. Also check your local BBMP / KSNDMC helplines — verify local numbers before relying on them.</p>
    </Panel>
  )
}
