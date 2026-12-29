// Same-origin JSON client. Cookies are HttpOnly; the CSRF token cookie is echoed in a header (double submit).

export class ApiError extends Error {
  status: number
  code: string
  extra: Record<string, unknown>
  constructor(status: number, code: string, message: string, extra: Record<string, unknown> = {}) {
    super(message)
    this.status = status
    this.code = code
    this.extra = extra
  }
}

// Anonymous public pages use their own CSRF cookie so they never disturb a signed-in staff session.
function csrfToken(path: string): string | null {
  const name = path.startsWith('/public/') ? 'tv_pcsrf' : 'tv_csrf'
  const m = document.cookie.match(new RegExp(`(?:^|;\\s*)${name}=([^;]+)`))
  return m ? decodeURIComponent(m[1]) : null
}

type Opts = { method?: string; body?: unknown; form?: FormData; signal?: AbortSignal }

export async function api<T = unknown>(path: string, opts: Opts = {}): Promise<T> {
  const method = opts.method ?? (opts.body !== undefined || opts.form ? 'POST' : 'GET')
  const headers: Record<string, string> = { Accept: 'application/json' }
  const tok = csrfToken(path)
  if (tok && method !== 'GET') headers['x-csrf-token'] = tok
  let body: BodyInit | undefined
  if (opts.form) body = opts.form
  else if (opts.body !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(opts.body)
  }
  const res = await fetch(`/api/v1${path}`, { method, headers, body, credentials: 'same-origin', signal: opts.signal })
  if (res.status === 204) return undefined as T
  const ct = res.headers.get('content-type') ?? ''
  const data = ct.includes('application/json') ? await res.json() : null
  if (!res.ok) {
    const d = (data?.detail ?? {}) as Record<string, unknown>
    const { code, message, ...extra } = d
    throw new ApiError(res.status, String(code ?? 'error'), String(message ?? res.statusText), extra)
  }
  return data as T
}

export const get = <T,>(path: string, signal?: AbortSignal) => api<T>(path, { signal })
export const post = <T,>(path: string, body?: unknown) => api<T>(path, { method: 'POST', body: body ?? {} })
export const patch = <T,>(path: string, body: unknown) => api<T>(path, { method: 'PATCH', body })
