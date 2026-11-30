const BASE: string = (import.meta as any).env?.VITE_API_BASE ?? '/api/v1'
const TOKEN_KEY = 'fw_token'
// Remove persisted legacy bearer credentials on upgrade.
localStorage.removeItem(TOKEN_KEY)

export class ApiError extends Error {
  status: number; detail: any
  constructor(status: number, detail: any) {
    super(typeof detail === 'string' ? detail : detail?.reason ?? detail?.detail ?? `HTTP ${status}`)
    this.status = status; this.detail = detail
  }
}
export const getToken = () => sessionStorage.getItem(TOKEN_KEY)
export const setToken = (t: string | null) => (t ? sessionStorage.setItem(TOKEN_KEY, t) : sessionStorage.removeItem(TOKEN_KEY))

async function request<T>(path: string, init: RequestInit = {}, signal?: AbortSignal): Promise<T> {
  const headers = new Headers(init.headers)
  const tok = getToken()
  if (tok) headers.set('Authorization', `Bearer ${tok}`)
  if (init.body && !(init.body instanceof FormData)) headers.set('Content-Type', 'application/json')
  let res: Response
  try { res = await fetch(`${BASE}${path}`, { ...init, headers, signal }) }
  catch (e) { if (signal?.aborted) throw e; throw new ApiError(0, 'Cannot reach the API. Is the backend running on port 8000?') }
  if (!res.ok) {
    let body: any = null
    try { body = await res.json() } catch { /* non-JSON error */ }
    const d = body?.detail
    throw new ApiError(res.status, Array.isArray(d) ? d.map((x: any) => x.msg).join('; ') : d ?? `HTTP ${res.status}`)
  }
  return res.json() as Promise<T>
}

export const api = {
  get: <T,>(p: string, s?: AbortSignal) => request<T>(p, {}, s),
  post: <T,>(p: string, body?: unknown) => request<T>(p, { method: 'POST', body: JSON.stringify(body ?? {}) }),
  patch: <T,>(p: string, body: unknown) => request<T>(p, { method: 'PATCH', body: JSON.stringify(body) }),
  postForm: <T,>(p: string, f: FormData) => request<T>(p, { method: 'POST', body: f }),
  url: (p: string) => `${BASE}${p}`,
}

/** Authenticated file download (plain <a href> cannot send the Authorization header). */
export async function downloadAuth(path: string, filename: string) {
  const tok = getToken()
  const res = await fetch(`${BASE}${path}`, { headers: tok ? { Authorization: `Bearer ${tok}` } : {} })
  if (!res.ok) throw new ApiError(res.status, res.status === 403 ? 'Not allowed for your role' : 'Download failed')
  const url = URL.createObjectURL(await res.blob())
  const a = document.createElement('a'); a.href = url; a.download = filename; a.click(); URL.revokeObjectURL(url)
}
