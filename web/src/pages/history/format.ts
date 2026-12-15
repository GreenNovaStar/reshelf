import type { Mode, OperationState, RunStatus } from '../../api'

export const STATUS_LABEL: Record<RunStatus, string> = {
  applying: 'interrupted',
  applied: 'applied',
  failed: 'stopped early',
  undone: 'undone',
  partially_undone: 'partially undone',
}

export const STATUS_CLASS: Record<RunStatus, string> = {
  applying: 'failed',
  applied: 'applied',
  failed: 'failed',
  undone: 'undone',
  partially_undone: 'partial',
}

/** Runs in these states still have changes that can be undone. */
export function canUndo(status: RunStatus): boolean {
  return status !== 'undone'
}

/** Plain-language status of one file in a run. */
export function operationLabel(
  state: OperationState,
  mode: Mode,
  error: string | null,
): { text: string; tone?: 'warn' | 'bad' } {
  switch (state) {
    case 'done':
      return { text: mode === 'rename' ? 'moved into library' : 'in library' }
    case 'undone':
      return { text: mode === 'rename' ? 'moved back' : 'removed' }
    case 'undo_failed':
      return { text: `kept: ${error ?? 'unknown reason'}`, tone: 'warn' }
    case 'failed':
      return { text: `failed: ${error ?? 'unknown error'}`, tone: 'bad' }
    case 'pending':
      return { text: 'interrupted (undo will check it)', tone: 'warn' }
  }
}

const MODE_LABEL: Record<Mode, string> = { link: 'link', copy: 'copy', rename: 'rename' }

export function modeLabel(mode: Mode): string {
  return MODE_LABEL[mode] ?? mode
}

/** "Today 20:52", "Yesterday 18:10", or "Dec 12, 2026 09:05", in local time. */
export function formatWhen(iso: string, now: Date = new Date()): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  const time = date.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })
  const startOfDay = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime()
  const days = Math.round((startOfDay(now) - startOfDay(date)) / 86_400_000)
  if (days === 0) return `Today ${time}`
  if (days === 1) return `Yesterday ${time}`
  const day = date.toLocaleDateString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  })
  return `${day} ${time}`
}
