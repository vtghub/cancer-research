// Thin fetch wrapper. `credentials: 'include'` sends/receives the httpOnly
// session cookie; in dev the Vite proxy (vite.config.ts) makes `/api` same-origin,
// and in production nginx does the same (see frontend/nginx.conf).

export interface User {
  id: string
  email: string
  created_at: string
}

export interface RunSummary {
  id: string
  gene_list: string[]
  status: 'pending' | 'running' | 'completed' | 'failed'
  created_at: string
  completed_at: string | null
}

export interface SignalScore {
  entity_id: string
  scorer: string
  score: number
  label: string | null
  explanation: {
    sub_signals?: Record<string, number | string | boolean | null>
    gene_role?: { role: string; mechanism: string; pathway: string }
    weights_used?: Record<string, number>
  }
}

export interface RunResults {
  scores: SignalScore[]
  features: unknown[]
  reports: Record<string, string>
}

export interface RunDetail extends RunSummary {
  results: RunResults | null
  error_message: string | null
}

export interface PluginsResponse {
  connectors: string[]
  feature_extractors: string[]
  signal_scorers: string[]
  reporters: string[]
}

class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, {
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    ...init,
  })
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: response.statusText }))
    throw new ApiError(response.status, body.detail ?? response.statusText)
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export const api = {
  register: (email: string, password: string) =>
    request<User>('/auth/register', { method: 'POST', body: JSON.stringify({ email, password }) }),

  login: (email: string, password: string) =>
    request<User>('/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) }),

  logout: () => request<void>('/auth/logout', { method: 'POST' }),

  me: () => request<User>('/auth/me'),

  listPlugins: () => request<PluginsResponse>('/plugins'),

  seedGenes: () => request<{ genes: string[] }>('/genes/seed'),

  createRun: (genes: string[]) =>
    request<RunSummary>('/runs', { method: 'POST', body: JSON.stringify({ genes }) }),

  listRuns: () => request<RunSummary[]>('/runs'),

  getRun: (runId: string) => request<RunDetail>(`/runs/${runId}`),
}

export { ApiError }
