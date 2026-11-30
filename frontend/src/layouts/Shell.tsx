import { useState } from 'react'
import { Link, NavLink, Outlet } from 'react-router-dom'
import { Menu, X, LogIn, LogOut } from 'lucide-react'
import { useApi } from '../hooks/useApi'
import { useAuth } from '../hooks/useAuth'
import { Label } from '../components/ui'

const NAV = [['/', 'Overview'], ['/map', 'Live Map'], ['/predictions', 'Predictions'], ['/history', 'Historical Data'], ['/alerts', 'Alerts'], ['/incidents', 'Incidents'], ['/model', 'Model Insights'], ['/research', 'Research'], ['/about', 'About']] as const

function Logo() {
  return (
    <Link to="/" className="flex items-center gap-3" aria-label="FLOODWATCH AI home">
      <svg viewBox="0 0 32 32" className="h-8 w-8" aria-hidden><rect width="32" height="32" rx="6" fill="#00E5C3" /><path d="M5 19c3-4 5 4 8 0s5 4 8 0 4 2 6 0M5 11c3-4 5 4 8 0s5 4 8 0 4 2 6 0" fill="none" stroke="#031B1B" strokeWidth="3" strokeLinecap="round" /></svg>
      <span className="font-display text-lg font-bold tracking-tight">FLOODWATCH <span className="text-accent">AI</span></span>
    </Link>
  )
}

function ApiStatus() {
  const { data, error } = useApi<any>('/health', { pollMs: 30000 })
  const ok = !!data && !error && data.database
  const enabled = data?.model?.inference_enabled === true
  const experimental = data?.model?.experimental === true
  const status = !ok ? 'API OFFLINE' : !data?.model?.available ? 'API · NO MODEL' : !enabled ? 'API · INFERENCE OFF' : experimental ? 'API · DEMO MODEL' : 'API · MODEL ON'
  const c = !ok ? '#FF4D4F' : enabled && !experimental ? '#3DDC97' : '#F4BB65'
  return (
    <span className="pill hidden lg:inline-flex" style={{ color: c, borderColor: `${c}55` }} title={ok ? status + (experimental ? ' (experimental artifact, not a validated forecast)' : '') : 'API unreachable'} role="status">
      <span className={`h-1.5 w-1.5 rounded-full ${ok ? 'live-dot' : ''}`} style={{ background: c }} />{status}
    </span>
  )
}

export default function Shell() {
  const [open, setOpen] = useState(false)
  const { token, role, logout } = useAuth()
  const link = ({ isActive }: { isActive: boolean }) => `rounded-md px-3 py-2 text-[15px] transition hover:text-accent ${isActive ? 'text-accent' : 'text-ink/90'}`
  return (
    <div className="flex min-h-screen flex-col">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-3 focus:top-3 focus:z-[2000] focus:rounded focus:bg-accent focus:px-3 focus:py-2 focus:text-bg">Skip to content</a>
      <header className="sticky top-0 z-[1500] border-b border-line bg-bg/90 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-[1400px] items-center justify-between gap-4 px-4 md:px-8">
          <Logo />
          <nav className="hidden items-center gap-1 xl:flex" aria-label="Primary">{NAV.map(([to, l]) => <NavLink key={to} to={to} end={to === '/'} className={link}>{l}</NavLink>)}</nav>
          <div className="flex items-center gap-3">
            <ApiStatus />
            {token ? <button className="btn-ghost !px-4 !py-2" onClick={logout}><LogOut className="h-4 w-4" />{role}</button>
              : <Link to="/login" className="btn-primary !px-4 !py-2"><LogIn className="h-4 w-4" />Sign in</Link>}
            <button className="btn-ghost !px-3 !py-2 xl:hidden" onClick={() => setOpen(o => !o)} aria-expanded={open} aria-label="Toggle menu">{open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}</button>
          </div>
        </div>
        {open && <nav className="border-t border-line px-4 py-3 xl:hidden" aria-label="Mobile">{NAV.map(([to, l]) => <NavLink key={to} to={to} end={to === '/'} onClick={() => setOpen(false)} className={({ isActive }) => `block border-b border-line/50 py-3 ${isActive ? 'text-accent' : ''}`}>{l}</NavLink>)}</nav>}
      </header>
      <main id="main" className="mx-auto w-full max-w-[1400px] flex-1 px-4 py-8 md:px-8"><Outlet /></main>
      <footer className="border-t border-line">
        <div className="mx-auto grid max-w-[1400px] gap-8 px-4 py-10 md:grid-cols-4 md:px-8">
          <div><Label>Presented as</Label><p className="mt-2 font-semibold">University research prototype</p></div>
          <div><Label>Weather data</Label><p className="mt-2"><a className="text-accent hover:underline" href="https://open-meteo.com/" target="_blank" rel="noreferrer">Open-Meteo.com</a> · CC BY 4.0</p></div>
          <div><Label>Basemap</Label><p className="mt-2">© OpenStreetMap contributors</p></div>
          <div><Label>Notice</Label><p className="mt-2 text-sm text-muted">Not an official warning system. Follow IMD / KSNDMC / BBMP advisories.</p></div>
        </div>
      </footer>
    </div>
  )
}
