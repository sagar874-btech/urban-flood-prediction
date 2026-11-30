import { useCallback, useEffect, useRef, useState } from 'react'
import { api, ApiError } from '../api/client'

export function useApi<T>(path: string | null, opts: { pollMs?: number } = {}) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [loading, setLoading] = useState<boolean>(!!path)
  const [updatedAt, setUpdatedAt] = useState<Date | null>(null)
  const ctl = useRef<AbortController | null>(null)

  const load = useCallback(async () => {
    if (!path) return
    ctl.current?.abort(); const c = new AbortController(); ctl.current = c
    setLoading(true)
    try { const d = await api.get<T>(path, c.signal); if (ctl.current === c && !c.signal.aborted) { setData(d); setError(null); setUpdatedAt(new Date()) } }
    catch (e: any) { if (ctl.current === c && !c.signal.aborted && e?.name !== 'AbortError') setError(e instanceof ApiError ? e : new ApiError(0, String(e))) }
    finally { if (ctl.current === c) setLoading(false) }
  }, [path])

  useEffect(() => { load(); return () => ctl.current?.abort() }, [load])
  useEffect(() => {
    if (!opts.pollMs || !path) return
    const id = setInterval(load, opts.pollMs); return () => clearInterval(id)
  }, [load, opts.pollMs, path])
  return { data, error, loading, updatedAt, refetch: load }
}
