import { useState } from 'react'
import {
  api,
  ApiError,
  type ApplyRequest,
  type ApplyResult,
  type Mode,
  type Plan,
  type UndoResult,
} from '../../api'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { blockedReason, files, VERB, type Blocked } from './actions'

interface Props {
  /** The request the current preview was made from; null while input is incomplete. */
  request: ApplyRequest | null
  plan: Plan | null
  loading: boolean
  /** Called after an apply or undo so the preview reflects the new state of the disk. */
  onChanged: () => void
}

type Phase =
  | { kind: 'idle' }
  // What the dialog showed: confirming sends exactly this, not whatever the form holds now.
  | { kind: 'confirming'; request: ApplyRequest; plan: Plan }
  | { kind: 'applying'; request: ApplyRequest; plan: Plan }
  // `mode` is the run's own: the form's Mode control can change after an apply.
  | { kind: 'applied'; result: ApplyResult; mode: Mode }
  | { kind: 'confirming-undo'; result: ApplyResult; mode: Mode }
  | { kind: 'undoing'; result: ApplyResult; mode: Mode }
  | { kind: 'undone'; result: UndoResult }
  | { kind: 'error'; message: string }

export function ActionBar({ request, plan, loading, onChanged }: Props) {
  const [phase, setPhase] = useState<Phase>({ kind: 'idle' })
  const mode: Mode = request?.mode ?? 'link'
  const verb = VERB[mode]
  const count = plan?.operations.length ?? 0
  const blocked = blockedReason(plan, loading)
  const canApply = request !== null && plan !== null && blocked === null && !loading

  async function apply(shown: ApplyRequest, shownPlan: Plan) {
    setPhase({ kind: 'applying', request: shown, plan: shownPlan })
    try {
      const result = await api.apply(shown)
      setPhase({ kind: 'applied', result, mode: shown.mode ?? 'link' })
    } catch (e) {
      setPhase({
        kind: 'error',
        message: e instanceof ApiError ? e.message : "Couldn't reach reshelf.",
      })
    } finally {
      onChanged()
    }
  }

  async function undo(result: ApplyResult, runMode: Mode) {
    setPhase({ kind: 'undoing', result, mode: runMode })
    try {
      setPhase({ kind: 'undone', result: await api.undo(result.run_id) })
    } catch (e) {
      setPhase({
        kind: 'error',
        message: e instanceof ApiError ? e.message : "Couldn't reach reshelf.",
      })
    } finally {
      onChanged()
    }
  }

  const dismiss = () => setPhase({ kind: 'idle' })

  return (
    <footer className="action-bar">
      <div className="msg">
        <Message phase={phase} blocked={blocked} onDismiss={dismiss} />
      </div>
      {(phase.kind === 'applied' || phase.kind === 'confirming-undo') && (
        <>
          <a className="btn" href={`#/history/${phase.result.run_id}`}>
            View in History
          </a>
          <button
            type="button"
            className="btn danger"
            onClick={() =>
              setPhase({ kind: 'confirming-undo', result: phase.result, mode: phase.mode })
            }
          >
            {phase.result.ok ? 'Undo' : 'Undo what was done'}
          </button>
        </>
      )}
      <button
        type="button"
        className="btn primary"
        disabled={!canApply || phase.kind === 'applying' || phase.kind === 'undoing'}
        onClick={() => request && plan && setPhase({ kind: 'confirming', request, plan })}
      >
        {verb.action} {files(count)}
      </button>

      {(phase.kind === 'confirming' || phase.kind === 'applying') && (
        <ConfirmDialog
          title={`${VERB[shownMode(phase.request)].action} ${files(phase.plan.operations.length)}?`}
          confirmLabel={`${VERB[shownMode(phase.request)].action} ${files(phase.plan.operations.length)}`}
          busy={phase.kind === 'applying'}
          confirmDisabled={phase.kind === 'confirming' && !sameRequest(phase.request, request)}
          onConfirm={() => void apply(phase.request, phase.plan)}
          onCancel={dismiss}
        >
          <p>
            From <span className="mono">{phase.plan.source_root}</span>
            <br />
            into <span className="mono">{phase.plan.dest_root}</span>
          </p>
          {phase.kind === 'confirming' && !sameRequest(phase.request, request) && (
            <p className="bad" role="alert">
              The folders or pattern changed since this preview. Cancel and check the new preview.
            </p>
          )}
          <p className="muted">
            {shownMode(phase.request) === 'rename'
              ? 'Your original files will be moved into the library.'
              : shownMode(phase.request) === 'copy'
                ? 'Your originals stay where they are; the library gets full copies.'
                : 'Your originals stay where they are; the library gets hardlinks to them.'}{' '}
            Every change is recorded, so you can undo this run.
          </p>
        </ConfirmDialog>
      )}
      {(phase.kind === 'confirming-undo' || phase.kind === 'undoing') && (
        <ConfirmDialog
          title={`Undo run ${phase.result.run_id}?`}
          confirmLabel="Undo"
          danger
          busy={phase.kind === 'undoing'}
          onConfirm={() => void undo(phase.result, phase.mode)}
          onCancel={() => setPhase({ kind: 'applied', result: phase.result, mode: phase.mode })}
        >
          <p>
            {phase.mode === 'rename'
              ? 'Files will be moved back to where they were.'
              : 'The files this run created in the library will be removed. Your originals are not touched.'}{' '}
            Anything that changed since the run is kept and reported.
          </p>
        </ConfirmDialog>
      )}
    </footer>
  )
}

function shownMode(request: ApplyRequest): Mode {
  return request.mode ?? 'link'
}

function sameRequest(a: ApplyRequest, b: ApplyRequest | null): boolean {
  return (
    b !== null &&
    a.source === b.source &&
    a.dest === b.dest &&
    a.pattern === b.pattern &&
    (a.regex ?? false) === (b.regex ?? false) &&
    (a.preset ?? 'plex') === (b.preset ?? 'plex') &&
    shownMode(a) === shownMode(b)
  )
}

function Message({
  phase,
  blocked,
  onDismiss,
}: {
  phase: Phase
  blocked: Blocked | null
  onDismiss: () => void
}) {
  switch (phase.kind) {
    case 'applied':
    case 'confirming-undo':
    case 'undoing':
      return phase.result.ok ? (
        <div className="banner ok-banner" role="status">
          Run {phase.result.run_id}: {files(phase.result.done)} {VERB[phase.mode].past}.
        </div>
      ) : (
        <div className="banner bad-banner" role="alert">
          Run {phase.result.run_id} stopped after {files(phase.result.done)}: {phase.result.error}
        </div>
      )
    case 'undone':
      return phase.result.ok ? (
        <div className="banner ok-banner" role="status">
          Undid run {phase.result.run_id}: {files(phase.result.undone)} reverted.{' '}
          <button type="button" className="link" onClick={onDismiss}>
            Dismiss
          </button>
        </div>
      ) : (
        <div className="banner warn-banner" role="alert">
          Undid {files(phase.result.undone)} from run {phase.result.run_id}, but kept{' '}
          {files(phase.result.problems.length)} for safety.{' '}
          <a className="link" href={`#/history/${phase.result.run_id}`}>
            See why in History
          </a>
        </div>
      )
    case 'error':
      return (
        <div className="banner bad-banner" role="alert">
          {phase.message}{' '}
          <button type="button" className="link" onClick={onDismiss}>
            Dismiss
          </button>
        </div>
      )
    default:
      return blocked ? (
        <div className={`banner ${blocked.tone === 'bad' ? 'bad-banner' : 'muted-banner'}`}>
          {blocked.text}
        </div>
      ) : null
  }
}
