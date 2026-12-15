import { describe, expect, it } from 'vitest'
import { canUndo, formatWhen, operationLabel } from './format'

describe('formatWhen', () => {
  const now = new Date(2026, 11, 14, 21, 0)

  it('says Today and Yesterday for recent runs', () => {
    expect(formatWhen(new Date(2026, 11, 14, 8, 5).toISOString(), now)).toMatch(/^Today /)
    expect(formatWhen(new Date(2026, 11, 13, 23, 59).toISOString(), now)).toMatch(/^Yesterday /)
  })

  it('uses a date for older runs', () => {
    expect(formatWhen(new Date(2026, 10, 2, 9, 0).toISOString(), now)).toMatch(/2026/)
  })

  it('returns unparseable input unchanged', () => {
    expect(formatWhen('not a date', now)).toBe('not a date')
  })
})

describe('operationLabel', () => {
  it('describes each state in plain language', () => {
    expect(operationLabel('done', 'link', null)).toEqual({ text: 'in library' })
    expect(operationLabel('done', 'rename', null)).toEqual({ text: 'moved into library' })
    expect(operationLabel('undone', 'copy', null)).toEqual({ text: 'removed' })
    expect(operationLabel('undone', 'rename', null)).toEqual({ text: 'moved back' })
    expect(operationLabel('undo_failed', 'link', 'the original is gone')).toEqual({
      text: 'kept: the original is gone',
      tone: 'warn',
    })
    expect(operationLabel('failed', 'link', 'Access is denied')).toEqual({
      text: 'failed: Access is denied',
      tone: 'bad',
    })
    expect(operationLabel('pending', 'link', null).tone).toBe('warn')
  })
})

describe('canUndo', () => {
  it('allows undo until a run is fully undone', () => {
    expect(
      ['applying', 'applied', 'failed', 'partially_undone'].every((s) => canUndo(s as never)),
    ).toBe(true)
    expect(canUndo('undone')).toBe(false)
  })
})
