import type { Mode, Plan } from '../../api'
import { relativePath } from './display'

export const VERB: Record<Mode, { action: string; past: string }> = {
  link: { action: 'Link', past: 'linked' },
  copy: { action: 'Copy', past: 'copied' },
  rename: { action: 'Move', past: 'moved' },
}

export function files(n: number): string {
  return `${n} ${n === 1 ? 'file' : 'files'}`
}

export interface Blocked {
  text: string
  /** "bad" needs fixing (conflicts); "muted" is just information. */
  tone: 'bad' | 'muted'
}

/** Why the apply button is disabled, or null when it can be used. */
export function blockedReason(plan: Plan | null, loading: boolean): Blocked | null {
  if (!plan) return loading ? { text: 'Waiting for the preview…', tone: 'muted' } : null
  if (plan.conflicts.length > 0) {
    const n = plan.conflicts.length
    const first = plan.conflicts[0]
    const name = relativePath(first.target, plan.dest_root).split('/').pop()
    const more = n > 1 ? ` (and ${n - 1} more)` : ''
    return {
      text: `${n === 1 ? '1 conflict' : `${n} conflicts`}: ${first.reason.replace(/\.$/, '')} (${name})${more}. Fix them and the preview refreshes.`,
      tone: 'bad',
    }
  }
  if (plan.operations.length === 0) {
    return {
      text: plan.skipped.length > 0 ? 'Everything is already in place.' : 'Nothing to change.',
      tone: 'muted',
    }
  }
  return null
}
