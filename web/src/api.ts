// Typed client for the reshelf HTTP API. Shapes mirror docs/api.md.

export type Mode = 'link' | 'copy' | 'rename'
export type MediaKind = 'episode' | 'movie'
export type RunStatus = 'applying' | 'applied' | 'failed' | 'undone' | 'partially_undone'
export type OperationState = 'pending' | 'done' | 'failed' | 'undone' | 'undo_failed'

export interface Info {
  version: string
  journal: string
}

export interface Preset {
  name: string
  description: string
}

export interface Folder {
  name: string
  path: string
}

export interface FolderListing {
  path: string | null
  parent: string | null
  home: string
  folders: Folder[]
}

export interface PlanRequest {
  source: string
  dest: string
  pattern: string
  regex?: boolean
  preset?: string
}

export interface ApplyRequest extends PlanRequest {
  mode?: Mode
}

export interface Match {
  subject: string
  fields: Record<string, string | number>
  spans: Record<string, [number, number]>
}

export interface PlannedOperation {
  source: string
  target: string
  companion_of: string | null
  match: Match | null
}

export interface Conflict {
  target: string
  sources: string[]
  reason: string
}

export interface Plan {
  source_root: string
  dest_root: string
  ok: boolean
  kind: MediaKind
  videos_total: number
  videos_matched: number
  operations: PlannedOperation[]
  unmatched: { path: string; subject: string }[]
  skipped: string[]
  conflicts: Conflict[]
  warnings: string[]
}

export interface ApplyResult {
  run_id: number
  done: number
  ok: boolean
  error: string | null
}

export interface Run {
  id: number
  created_at: string
  mode: Mode
  source_root: string
  dest_root: string
  preset: string
  pattern: string
  status: RunStatus
  files: number
}

export interface RunOperation {
  source: string
  target: string
  state: OperationState
  error: string | null
}

export interface RunDetail extends Run {
  operations: RunOperation[]
}

export interface UndoResult {
  run_id: number
  undone: number
  ok: boolean
  problems: string[]
}

/** An error response from the API, with FastAPI's `detail` payload. */
export class ApiError extends Error {
  readonly status: number
  readonly detail: unknown

  constructor(status: number, detail: unknown) {
    super(ApiError.describe(detail, status))
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }

  private static describe(detail: unknown, status: number): string {
    if (typeof detail === 'string') return detail
    if (detail && typeof detail === 'object' && 'message' in detail) {
      return String((detail as { message: unknown }).message)
    }
    if (Array.isArray(detail) && detail[0] && typeof detail[0] === 'object' && 'msg' in detail[0]) {
      return String(detail[0].msg)
    }
    return `Request failed (${status})`
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init)
  const text = await response.text()
  let body: unknown = text
  try {
    body = text ? JSON.parse(text) : null
  } catch {
    // Non-JSON error bodies (e.g. "Invalid host header") stay as text.
  }
  if (!response.ok) {
    const detail = body && typeof body === 'object' && 'detail' in body ? body.detail : body
    throw new ApiError(response.status, detail)
  }
  return body as T
}

function post<T>(path: string, body?: unknown): Promise<T> {
  return request<T>(path, {
    method: 'POST',
    headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
}

/** Fired on window after anything that adds or changes runs (apply, undo). */
export const RUNS_CHANGED = 'reshelf:runs-changed'

function announceRunsChanged<T>(result: Promise<T>): Promise<T> {
  // Even failed requests may have changed runs (e.g. an apply that stopped partway).
  return result.finally(() => window.dispatchEvent(new Event(RUNS_CHANGED)))
}

export const api = {
  info: () => request<Info>('/info'),
  presets: () => request<Preset[]>('/presets'),
  listFolders: (path?: string) =>
    request<FolderListing>(path ? `/fs/list?path=${encodeURIComponent(path)}` : '/fs/list'),
  preview: (body: PlanRequest, signal?: AbortSignal) =>
    request<Plan>('/preview', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal,
    }),
  apply: (body: ApplyRequest) => announceRunsChanged(post<ApplyResult>('/apply', body)),
  runs: () => request<Run[]>('/runs'),
  run: (id: number) => request<RunDetail>(`/runs/${id}`),
  undo: (id: number) => announceRunsChanged(post<UndoResult>(`/runs/${id}/undo`)),
}
