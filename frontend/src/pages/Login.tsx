import { FormEvent, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ApiError } from '../api/client'
import { useAuth } from '../hooks/useAuth'
import { Label, Notice, Panel, Spinner } from '../components/ui'

export default function Login() {
  const { login, register } = useAuth(); const nav = useNavigate()
  const [mode, setMode] = useState<'login' | 'register'>('login'); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false)
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault(); setErr(''); setBusy(true); const f = new FormData(e.currentTarget)
    try { mode === 'login' ? await login(f.get('email') as string, f.get('password') as string) : await register(f.get('email') as string, f.get('name') as string, f.get('password') as string); nav('/') }
    catch (x) { setErr((x as ApiError).message) } finally { setBusy(false) }
  }
  return (
    <div className="mx-auto max-w-md py-10">
      <Label className="text-accent">Account</Label><h1 className="h-display mb-6 mt-3 text-5xl">{mode === 'login' ? 'Sign in' : 'Register'}</h1>
      <Panel><form onSubmit={submit} className="space-y-4 p-6">
        {mode === 'register' && <label className="block"><Label>Display name</Label><input name="name" required minLength={2} className="input mt-1" /></label>}
        <label className="block"><Label>Email</Label><input name="email" type="email" required autoComplete="email" className="input mt-1" /></label>
        <label className="block"><Label>Password{mode === 'register' && ' (min 10 characters)'}</Label><input name="password" type="password" required minLength={mode === 'register' ? 10 : 1} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} className="input mt-1" /></label>
        {err && <Notice tone="error">{err}</Notice>}
        <button className="btn-primary w-full" disabled={busy}>{busy && <Spinner />}{mode === 'login' ? 'SIGN IN' : 'CREATE ACCOUNT'}</button>
        <button type="button" className="w-full text-sm text-muted hover:text-accent" onClick={() => { setMode(m => m === 'login' ? 'register' : 'login'); setErr('') }}>{mode === 'login' ? 'Need an account? Register' : 'Have an account? Sign in'}</button>
      </form></Panel>
    </div>
  )
}
