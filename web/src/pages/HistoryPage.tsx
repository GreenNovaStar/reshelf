import { useCallback, useEffect, useState } from 'react'
import { api, ApiError, RUNS_CHANGED, type Run, type RunDetail, type UndoResult } from '../api'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { useRunId } from '../route'
import { files } from './newrun/actions'
import { relativePath } from './newrun/display'
import { presetLabel } from './newrun/settings'
import {
  canUndo,
  formatWhen,
  modeLabel,
  operationLabel,
  STATUS_CLASS,
  STATUS_LABEL,
} from './history/format'

/** Rows rendered in a run's file list. */
const ROW_LIMIT = 500

function errorText(e: unknown): string {
  return e instanceof ApiError ? e.message : "Couldn't reach reshelf."
}

export function HistoryPage() {
  const [runs, setRuns] = useState<Run[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const routeId = useRunId()
  const selectedId = routeId ?? runs?.[0]?.id ?? null

  const load = useCallback(() => {
    api.runs().then(
      (list) => {
        setRuns(list)
        setError(null)
      },
      (e: unknown) => setError(errorText(e)),
    )
  }, [])

  useEffect(() => {
    load()
    window.addEventListener(RUNS_CHANGED, load)
    return () => window.removeEventListener(RUNS_CHANGED, load)
  }, [load])

  return (
    <main className="page">
      <header className="page-header">
        <h1>History</h1>
        <span className="sub">Every run is recorded, so any of them can be undone.</span>
      </header>
      <div className="content">
        {error && <div className="error-banner">{error}</div>}
        {runs === null ? (
          !error && <div className="empty">Loading…</div>
        ) : runs.length === 0 ? (
          <div className="card empty">
            No runs yet. Build a library from <a href="#/">New run</a>, and it will show up here.
          </div>
        ) : (
          <div className="history-split">
            <nav className="card run-list" aria-label="Runs">
              {runs.map((run) => (
                <a
                  key={run.id}
                  href={`#/history/${run.id}`}
                  className={`run-item${run.id === selectedId ? ' sel' : ''}`}
                  aria-current={run.id === selectedId ? 'true' : undefined}
                >
                  <div className="run-top">
                    <b>Run {run.id}</b>
                    <StatusPill status={run.status} />
                  </div>
                  <div className="run-meta">
                    {formatWhen(run.created_at)} · {modeLabel(run.mode)} · {files(run.files)}
                  </div>
                  <div className="run-meta mono">
                    {run.source_root} → {run.dest_root}
                  </div>
                </a>
              ))}
            </nav>
            {selectedId !== null && <RunPanel key={selectedId} id={selectedId} />}
          </div>
        )}
      </div>
    </main>
  )
}

function StatusPill({ status }: { status: Run['status'] }) {
  return <span className={`pill ${STATUS_CLASS[status]}`}>{STATUS_LABEL[status]}</span>
}

type UndoPhase =
  | { kind: 'idle' }
  | { kind: 'confirming' }
  | { kind: 'undoing' }
  | { kind: 'done'; result: UndoResult }
  | { kind: 'error'; message: string }

function RunPanel({ id }: { id: number }) {
  const [run, setRun] = useState<RunDetail | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [phase, setPhase] = useState<UndoPhase>({ kind: 'idle' })

  const load = useCallback(() => {
    api.run(id).then(
      (detail) => {
        setRun(detail)
        setError(null)
      },
      (e: unknown) => setError(errorText(e)),
    )
  }, [id])

  useEffect(load, [load])

  async function undo() {
    setPhase({ kind: 'undoing' })
    try {
      setPhase({ kind: 'done', result: await api.undo(id) })
    } catch (e) {
      setPhase({ kind: 'error', message: errorText(e) })
    }
    load()
  }

  if (error) return <section className="card run-detail error-banner">{error}</section>
  if (!run) return <section className="card run-detail empty">Loading…</section>

  const kept = run.operations.filter((op) => op.state === 'undo_failed')
  const failed = run.operations.find((op) => op.state === 'failed')
  const undoable = canUndo(run.status)

  return (
    <section className="card run-detail" aria-label={`Run ${run.id}`}>
      <div className="row run-detail-head">
        <div className="run-title">
          Run {run.id} <StatusPill status={run.status} />
        </div>
        {undoable && (
          <button
            type="button"
            className="btn danger"
            onClick={() => setPhase({ kind: 'confirming' })}
          >
            {run.status === 'partially_undone' ? 'Retry undo' : 'Undo'}
          </button>
        )}
      </div>

      <dl className="kv">
        <dt>When</dt>
        <dd>{formatWhen(run.created_at)}</dd>
        <dt>Source</dt>
        <dd className="mono">{run.source_root}</dd>
        <dt>Library</dt>
        <dd className="mono">{run.dest_root}</dd>
        <dt>Layout</dt>
        <dd>
          {presetLabel(run.preset)} · {modeLabel(run.mode)} mode
        </dd>
        <dt>Pattern</dt>
        <dd className="mono">{run.pattern}</dd>
      </dl>

      {phase.kind === 'done' && phase.result.ok && (
        <div className="banner ok-banner" role="status">
          Undid {files(phase.result.undone)}.
        </div>
      )}
      {phase.kind === 'error' && (
        <div className="banner bad-banner" role="alert">
          {phase.message}
        </div>
      )}
      {kept.length > 0 && (
        <div className="banner warn-banner" role="alert">
          <b>{kept.length === 1 ? '1 file was' : `${kept.length} files were`} kept for safety.</b>{' '}
          Undo only removes or moves files it can prove it made, and won&apos;t lose your data. The
          reason is listed next to each file below. Sort those out (move them back or delete them
          yourself), then retry the undo.
        </div>
      )}
      {failed && run.status !== 'undone' && (
        <div className="banner bad-banner">
          This run stopped early: {failed.error}. Undo reverses what was done before that.
        </div>
      )}

      <table className="mono preview-table">
        <thead>
          <tr>
            <th>File</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {run.operations.slice(0, ROW_LIMIT).map((op) => {
            const label = operationLabel(op.state, run.mode, op.error)
            const path = relativePath(op.target, run.dest_root)
            const slash = path.lastIndexOf('/')
            return (
              <tr key={op.target}>
                <td>
                  <span className="dir">{path.slice(0, slash + 1)}</span>
                  {path.slice(slash + 1)}
                </td>
                <td className={`op-state ${label.tone ?? ''}`}>{label.text}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
      {run.operations.length > ROW_LIMIT && (
        <div className="more-rows">
          Showing the first {ROW_LIMIT} of {run.operations.length}.
        </div>
      )}

      {(phase.kind === 'confirming' || phase.kind === 'undoing') && (
        <ConfirmDialog
          title={`Undo run ${run.id}?`}
          confirmLabel="Undo"
          danger
          busy={phase.kind === 'undoing'}
          onConfirm={() => void undo()}
          onCancel={() => setPhase({ kind: 'idle' })}
        >
          <p>
            {run.mode === 'rename'
              ? `Moves ${files(run.files)} back to where they were in ${run.source_root}.`
              : `Removes the ${files(run.files)} this run created in ${run.dest_root}. Your originals are not touched.`}
          </p>
          <p className="muted">
            Anything that changed since the run is kept and reported, and empty folders the run
            created are removed.
          </p>
        </ConfirmDialog>
      )}
    </section>
  )
}
